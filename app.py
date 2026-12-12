import json
import os
import re
import time

import pandas as pd
import streamlit as st

import engine
import investigate
import audit
import questions
from cyrillic import has_cyrillic
from i18n import LANGUAGES, country_name, register_text, tr

st.set_page_config(page_title="ExportGuard", page_icon="🛡️", layout="wide")
# What the form starts with. Kept in session state so typed text survives a language change.
DEFAULTS = {
    "item": "FPV drone flight controller with thermal camera module and encrypted datalink",
    "buyer": "Baltic Precision Trading OU",
    "country": "Estonia",
    "notes": "",
    "check_mode": "Quick check",
    "company": "Acme Drones Ltd",
    "counterparties": "Northern Star Components FZE, United Arab Emirates, Supplier\n"
                      "Caspian Logistics Holdings Ltd, Cyprus, Investor\n"
                      "Baltic Angels Fund, Estonia, Investor\n"
                      "Kyiv Robotics Partners, Ukraine, Investor",
    "email_text": "",
    **{f"deal_{key}": value for key, value in engine.DEAL_DEFAULTS.items()},
}
for key, value in DEFAULTS.items():
    # Assigned on every run: translated labels make Streamlit treat the fields as new ones
    st.session_state[key] = st.session_state.get(key, value)

lang = st.radio("Language / Мова", list(LANGUAGES), format_func=LANGUAGES.get, horizontal=True, key="lang")


def t(text, /, **values):
    """Text in the selected language."""
    return tr(text, lang, **values)


st.title("ExportGuard")
st.caption(t("Export control and sanctions checks for small defence tech teams, in minutes not weeks."))

mode = []
mode.append(t("AI on" if os.getenv("ANTHROPIC_API_KEY") else "AI off (demo heuristics)"))
screening = engine.screening_mode()
mode.append(t({
    "api": "screening: real OpenSanctions data (live API)",
    "bulk": "screening: real OpenSanctions data",
    "demo": "screening: demo (fictional watchlist)",
}[screening]))
if screening == "bulk":
    mode[-1] = t("{mode} ({date}) plus fictional demo entities", mode=mode[-1],
                 date=engine.bulk_data_date().strftime("%d.%m.%Y" if lang == "uk" else "%d %b %Y"))
    with st.spinner(t("Loading sanctions data...")):
        engine.load_bulk_data()
registers = "GLEIF + Companies House" if os.getenv("COMPANIES_HOUSE_API_KEY") else "GLEIF"
mode.append(t("ownership: live registers ({registers}), then " + ("OpenSanctions" if screening == "api" else "demo (fictional)"),
              registers=registers))
st.info(t("Mode: ") + " · ".join(mode))

COLORS = {"STOP": "red", "ESCALATE": "orange", "CLEAR": "green"}


def show_verdict(v):
    st.markdown(f"## :{COLORS[v]}[{v}]")


def show_warnings(warnings):
    """Say when an AI step failed and the offline fallback was used."""
    if warnings:
        st.warning("  \n".join(warnings), icon="⚠️")


BADGES = {
    "verified": "green-badge[✓ {}]", "risk": "red-badge[! {}]", "not_found": "orange-badge[? {}]",
    "opaque": "orange-badge[? {}]", "demo": "gray-badge[{}]", "not_checked": "gray-badge[– {}]",
}
BADGE_LABELS = {"verified": "Verified", "risk": "Risk found", "not_found": "Not found", "opaque": "Opaque",
                "demo": "Demo record", "not_checked": "Not checked"}


def check_lines(checks):
    """Checks from engine.verify_order or engine.verify_counterparty, one line each with a status badge."""
    return "  \n".join(f":{BADGES[c['status']].format(t(BADGE_LABELS[c['status']]))} {plain(c['text'])}" for c in checks)


def show_verification(checks):
    with st.container(border=True):
        st.markdown(f"**{t('What we could and couldn’t verify')}**")
        st.markdown(check_lines(checks))


def choose_company(buyer, choice):
    """Button callback: remember the company, put its legal name in the form and run the check again."""
    if "name" in choice and not has_cyrillic(buyer):  # a Cyrillic name stays, so it is still screened as written
        buyer = st.session_state["buyer"] = choice["name"]
    st.session_state["pick"] = {"buyer": buyer, **choice}
    st.session_state["run_again"] = True


def show_picker(identity):
    """Ask which company is meant when the registers have several with this name."""
    if not identity["matches"]:
        return
    with st.container(border=True):
        name = plain(identity["query"])
        st.markdown("**" + (
            t("“{name}” matches {n} companies. Which one is the buyer?", name=name, n=identity["total"])
            if identity["status"] == "ambiguous" else t("“{name}” was not found. Did you mean one of these?", name=name)) + "**")
        for i, match in enumerate(identity["matches"]):
            st.button(plain(engine.describe_match(match)), key=f"pick-{i}", on_click=choose_company,
                      args=(identity["query"], match))
        st.button(t("None of these"), key="pick-none", on_click=choose_company, args=(identity["query"], {"none": True}))
        st.caption(t("Not listed? Type the full legal name in the Buyer field and run the check again."))


def show_regulatory_basis(verdict, checked_item):
    """Rules behind a verdict, and what to do next with the regulator on STOP or ESCALATE."""
    with st.expander(t("Regulatory basis")):
        for rule, used in engine.regulatory_basis(checked_item, lang):
            st.markdown(f"- **{rule}**  \n  {used}")
        steps = engine.regulator_next_steps(verdict, checked_item, lang)
        if steps:
            st.markdown(t("**Next step with the regulator** (depends on where you export from)"))
            st.markdown("\n".join(f"- **{place}:** {step}" for place, step in steps))
        st.caption(t("Decision support only, not legal advice. Check the current official texts before acting."))


@st.fragment
def show_draft_button(r):
    """Draft button. A fragment, so clicking it keeps the results on screen."""
    if r["verdict"] == "CLEAR":
        return
    to_buyer = r["verdict"] == "ESCALATE"
    if st.button(t("Draft email to buyer" if to_buyer else "Draft internal note"), icon="✉️" if to_buyer else "📝"):
        warnings = []
        with st.spinner(t("Drafting...")):
            draft = engine.draft_followup(r, warnings, lang)
        show_warnings(warnings)
        st.code(draft["text"], language=None, wrap_lines=True)
        origin = t("Drafted by Claude" if draft["source"] == "Claude" else "Standard template")
        st.caption(f"{origin}. {t('Nothing is sent, review it before use.')} " + t(
            "It does not tell the buyer what the check found." if to_buyer else "Internal only, do not share with the buyer."))


# Offline checks finish in milliseconds, so hold each step on screen at least this long.
# Slower live steps are not delayed further. Set to 0 to turn pacing off.
MIN_STEP_SECONDS = 0.8

STEP_LABELS = {
    "translation": "Reading Ukrainian or Russian text",
    "identity": "Identifying the buyer in public registers",
    "classification": "Classifying item",
    "screens": "Screening buyer against sanctions lists",
    "ownership": "Tracing hidden owners",
    "destination": "Checking destination",
    "flags": "Scanning order notes for red flags",
    "deal": "Checking the other deal details",
    "memo": "Writing memo",
}


def step_summary(step, r):
    """One line for a finished step: (icon, text)."""
    if step == "translation":
        names = " / ".join(r["buyer_latin"])
        text = t("spellings checked: {names}", names=plain(names)) if names else t("done")
        return "⚠️" if r["ai_failed"] else "✅", text
    if step == "identity":
        if engine.is_identified(r):
            return "✅", plain(engine.describe_identity(r, lang))
        return "⚠️", plain(engine.describe_unidentified(r, lang, short=True))
    if step == "classification":
        if r.get("ai_failed"):
            return "⚠️", t("AI unavailable, item needs a manual check")
        if r.get("controlled") is False:
            return "✅", t("no controlled categories matched")
        codes = ", ".join(r.get("likely_codes") or []) or t("no codes suggested")
        return "⚠️", t("controlled" if r.get("controlled") is True else "may be controlled") + f": {codes}"
    if step == "screens":
        names = [h["name"] for s in r for h in s["hits"]]
        icon = "🛑" if any(engine.is_blocking(s["hits"]) for s in r) else "⚠️"
        return (icon, t("matches {names}", names=", ".join(names))) if names else ("✅", t("no direct match"))
    if step == "ownership":
        if any(f["controlling"] and engine.is_blocking(f["hits"]) for f in r["findings"]):
            return "🛑", t("a sanctioned owner controls this buyer")
        if r["findings"]:
            return "⚠️", t("sanctioned owner found, without confirmed control")
        if r.get("opaque"):
            return "⚠️", t("no sanctioned owners found, but part of the chain is unknown")
        if r.get("widely_held") and not r["edges"]:
            return "✅", t("no one is known to control this buyer")
        return "✅", t("no sanctioned owners found" if r["edges"] else "no ownership records found")
    if step == "destination":
        icon = {"EMBARGOED": "🛑", "STANDARD": "✅"}.get(r["level"], "⚠️")
        return icon, f"{country_name(r['country'], lang)}, {t(r['level']).lower()}"
    if step == "deal":
        problems = [h["name"] for s in r["screens"] for h in s["hits"]] + [t(f) for f in r["flags"]]
        blocked = engine.counterparty_verdict(r["screens"], r["places"], r["findings"]) == "STOP"
        if not problems and (r["findings"] or r["gaps"] or (r["end_user"] and not engine.is_identified(r["end_user"]["identity"]))):
            problems = [t("the end user could not be fully verified")]
        return "🛑" if blocked else "⚠️" if problems else "✅", plain("; ".join(problems) or t("none found"))
    if step == "flags":
        return ("⚠️", "; ".join(t(f) for f in r)) if r else ("✅", t("none found"))
    return "✅", t("done")


def live_steps(status):
    """Callback for engine.run_export_check that reports each step in an st.status box."""
    started = time.monotonic()
    line = None  # placeholder for the current step, filled in when it finishes

    def on_step(step, result):
        nonlocal started, line
        if result is None:
            status.update(label=f"{t(STEP_LABELS[step])}...", expanded=True)  # stays open only if repeated here
            line = status.empty()
            line.markdown(f"⏳ **{t(STEP_LABELS[step])}**")
            started = time.monotonic()
            return
        time.sleep(max(0, MIN_STEP_SECONDS - (time.monotonic() - started)))
        if step == "owner":
            mark = f"🛑 **{t('sanctioned')}**" if result["sanctioned"] else t("clean")
            status.markdown("&emsp;↳ " + t("Level {depth} owner: {name}, {mark}", depth=result["depth"], name=result["name"], mark=mark))
        else:
            icon, text = step_summary(step, result)
            line.markdown(f"{icon} **{t(STEP_LABELS[step])}**: {text}")
        started = time.monotonic()

    return on_step


# "Lights up" the card of each agent as its state changes (the state is part of the container key)
CARD_CSS = """<style>
[class*="st-key-card-"] {transition: all .3s; min-height: 9rem;}
[class*="st-key-card-"][class*="-waiting-"] {opacity: .55;}
[class*="st-key-card-"][class*="-working-"] {border: 2px solid #f59e0b; background: rgba(245,158,11,.12); box-shadow: 0 0 14px rgba(245,158,11,.45);}
[class*="st-key-card-"][class*="-done-"] {border: 2px solid #22a06b; background: rgba(34,160,107,.07);}
[class*="st-key-card-"][class*="-problem-"] {border: 2px solid #d9534f; background: rgba(217,83,79,.08);}
</style>"""
CARD_ICONS = {"Investigator": "🔎", "Sanctions": "🚫", "Ownership": "🕸️", "Classifier": "🧪", "Licence": "📄", "Lead": "🧭"}
CARD_STATES = {"waiting": t("Waiting"), "working": f":orange[● {t('Working')}]", "done": f":green[✓ {t('Done')}]",
               "problem": f":red[{t('Problem')}]"}


def live_team():
    """Draw the agent cards. Returns the callback for investigate.investigate."""
    st.html(CARD_CSS)
    bar = st.progress(0.0, t("Starting the team"))
    cards, drawn = {}, 0
    for row in (list(investigate.AGENTS)[:3], list(investigate.AGENTS)[3:]):
        for column, agent in zip(st.columns(3), row):
            cards[agent] = {"slot": column.empty(), "state": "waiting", "now": [], "log": []}

    def draw(agent):
        nonlocal drawn
        drawn += 1  # keys must be unique within a run
        card = cards[agent]
        with card["slot"].container(border=True, key=f"card-{agent}-{card['state']}-{drawn}"):
            st.markdown(f"**{CARD_ICONS[agent]} {t(agent)}** · {CARD_STATES[card['state']]}")
            st.caption(t(investigate.AGENTS[agent]))
            for title in card["now"]:
                st.markdown(f"⏳ {plain(title)}")
            for title, text in card["log"]:
                st.markdown(f"**{plain(title)}**  \n{text}")

    def on_event(e):
        bar.progress(min(1.0, e["elapsed"] / investigate.TIME_LIMIT),
                     t("{used} of {calls} tool calls · {elapsed} of {limit} seconds", used=e["used"],
                       calls=investigate.MAX_TOOL_CALLS, elapsed=f"{e['elapsed']:.0f}", limit=investigate.TIME_LIMIT))
        if not e["agent"]:
            return
        card = cards[e["agent"]]
        if e["agent"] == "Lead":
            card["now"] = [e["title"]] if e["state"] == "working" else []
            if e["text"]:
                card["log"].append((e["title"], e["text"]))
            card["state"] = e["state"]
        else:
            if e["state"] == "working":
                card["now"].append(e["title"])
            else:
                card["now"].remove(e["title"])
                card["log"].append((e["title"], e["text"]))
            card["state"] = "working" if card["now"] else e["state"]
        draw(e["agent"])
        if e["agent"] == "Lead" and e["state"] == "problem":  # the investigation failed, so nobody is working any more
            for agent, other in cards.items():
                if other["state"] == "working":
                    other["state"], other["now"] = "problem", []
                    draw(agent)

    for agent in cards:
        draw(agent)
    return on_event


def plain(text):
    """Show text as typed, without Markdown formatting."""
    return re.sub(r"([\\`*_\[\]$<>~#|:])", r"\\\1", text)


def run_quick_check(*order, pick, deal):
    with st.status(t("Starting checks..."), expanded=True) as status:
        r = engine.run_export_check(*order, on_step=live_steps(status), lang=lang, pick=pick, deal=deal)
        status.update(label=t("All checks complete"), state="complete", expanded=False)
    return r


def run_investigation(*order, pick, deal):
    """Investigate with the agent team, or fall back to the Quick check if that fails.

    Returns None if the user first has to choose between companies with the same name.
    """
    on_event = live_team()
    try:
        return investigate.investigate(*order, on_event=on_event, lang=lang, pick=pick, deal=deal)
    except investigate.PickBuyer as e:
        show_picker(e.identity)
        return None
    except investigate.InvestigationError as e:
        st.warning(t("The investigation stopped because {reason}. Running the Quick check instead.", reason=e), icon="⚠️")
        return run_quick_check(*order, pick=pick, deal=deal)


def show_ownership_source(trace):
    """Under a chain from the live registers: where it comes from, and what it does not show."""
    if trace.get("live"):
        st.caption("  \n".join([
            t("Source: live company registers (GLEIF, and Companies House if a key is set)."),
            *(plain(engine.describe_gap(g, lang)) for g in trace["opaque"]),
            *(plain(engine.describe_widely_held(n, lang)) for n in trace["widely_held"]),
            *(plain(register_text(n, lang)) for n in trace["notes"])]))


def show_export_result(r):
    show_verdict(r["verdict"])
    show_warnings(r["warnings"])
    show_picker(r["identity"])
    checks = engine.verify_order(r, lang) + engine.verify_deal(r, lang)
    show_verification(checks)
    show_regulatory_basis(r["verdict"], checked_item=True)
    st.markdown(r["memo"])
    if r.get("sources"):
        st.markdown(f"**{t('Web sources')}**  \n" + "  \n".join(
            f"{i}. [{plain(s['title'])}]({s['url']})" for i, s in enumerate(r["sources"], 1)))
        st.caption(t("Found by AI web search. Open and check a source before relying on it."))
    show_draft_button(r)
    if r["verdict"] != "CLEAR":
        asks = questions.buyer_questions(r, engine.verify_order(r, lang), lang)
        with st.expander(t("Questions to ask the buyer") + f" ({len(asks)})", icon="❓"):
            st.caption(t("Send these before going further. Each one closes a gap the check found."))
            st.markdown("\n".join(f"{i}. **{plain(qq)}**  \n   _{plain(why)}_" for i, (qq, why) in enumerate(asks, 1)))
    name, record = audit.build_record(r, checks, engine.regulatory_basis(True, lang), lang,
                                      st.session_state.get("notes", ""))
    st.download_button(t("Download compliance record"), record, name, mime="text/html", icon="🗂️",
                       help=t("Timestamped record with a sign-off box. Open it and print to PDF to keep it with the order."))
    st.subheader(t("Ownership chain"))
    if r["ownership"]["edges"]:
        st.graphviz_chart(engine.ownership_dot(r["ownership"], lang))
    elif not r["ownership"].get("live"):
        st.caption(t("No ownership records found for this buyer."))
    show_ownership_source(r["ownership"])
    end_user = engine.deal_of(r)["end_user"]
    if end_user and (end_user["trace"]["edges"] or end_user["trace"].get("live")):
        st.markdown(f"**{t('End user')}: {plain(end_user['identity']['query'])}**")
        if end_user["trace"]["edges"]:
            st.graphviz_chart(engine.ownership_dot(end_user["trace"], lang))
        show_ownership_source(end_user["trace"])
    with st.expander(t("Agent steps")):
        if r.get("translation"):
            st.write(t("0. Translation"), r["translation"])
        st.write(t("0b. Buyer identity"), r["identity"])
        st.write(t("1. Classification"), r["classification"])
        st.write(t("2. Sanctions screen"), r["screens"] + r.get("linked_screens", []))
        st.write(t("2b. Hidden owner search"), r["ownership"]["findings"])
        st.write(t("3. Destination"), r["destination"])
        st.write(t("4. End-use red flags"), r["flags"])
        if r.get("deal"):
            st.write(t("5. Deal details"), r["deal"])


tab1, tab2, tab3 = st.tabs([t("Export check"), t("Investor and supplier screen (VC)"), t("Batch screen")])


def load_ukrainian_sample():
    sample = json.loads((engine.DATA / "sample_order_uk.json").read_text(encoding="utf-8"))
    st.session_state.update({key: sample[key] for key in ("item", "buyer", "country", "notes")})
    # Details of another deal must not be mixed into the sample
    st.session_state.update({f"deal_{key}": value for key, value in engine.DEAL_DEFAULTS.items()})


ORDER_LABELS = {"item": "Item or parts list", "buyer": "Buyer", "country": "Destination country", **engine.DEAL_LABELS}


def fill_from_email(email):
    """Put what Claude finds in the email into the form. Must run before the form fields are drawn."""
    try:
        with st.spinner(t("Reading the email...")):
            found = engine.extract_deal(email)
    except Exception as e:
        st.error(t("The email could not be read: {reason}. The form was not changed.", reason=engine._failure_reason(e, lang)))
        return
    if not found:
        st.warning(t("No order details were found in this text. The form was not changed."))
        return
    for key, value in found.items():
        st.session_state[key if key in ("item", "buyer", "country") else f"deal_{key}"] = value
    if "order_value" in found and "currency" not in found:
        st.session_state["deal_currency"] = None  # the one in the form belonged to another amount
    # The notes are searched for red flags, so the email goes there too, unless the user wrote notes of their own
    in_notes = st.session_state["notes"].strip() in ("", st.session_state.get("email_in_notes", ""))
    if in_notes:
        st.session_state["notes"] = st.session_state["email_in_notes"] = email.strip()
    st.session_state["deal_open"] = True
    st.session_state["filled"] = {"found": [k for k in ORDER_LABELS if k in found],
                                  "missing": [k for k in ORDER_LABELS if k not in found], "in_notes": in_notes}


def show_filled():
    """After filling the form from an email: what was found, what was not, and a reminder to check it."""
    filled = st.session_state.get("filled")
    if not filled:
        return
    lines = [t("Filled in from the email: {fields}.", fields=", ".join(t(ORDER_LABELS[k]) for k in filled["found"]))]
    if filled["missing"]:
        lines.append(t("Not found, so left as they were: {fields}.", fields=", ".join(t(ORDER_LABELS[k]) for k in filled["missing"])))
    if not filled["in_notes"]:
        lines.append(t("Your order notes were kept. Add the email there yourself if it should be searched for warning signs."))
    lines.append(t("AI can misread an email. Compare every field with it before you run the check."))
    st.info("  \n".join(lines), icon="📋")


def deal_inputs():
    """The optional fields. Returns them with the keys of engine.DEAL_DEFAULTS."""
    def country_input(label, key):
        return st.selectbox(t(label), engine.COUNTRIES, index=None, key=key, accept_new_options=True, placeholder=t("Not given"),
                            format_func=lambda c: country_name(c, lang))

    def choice(label, options, key, **kwargs):
        return st.selectbox(t(label), options, index=None, key=key, placeholder=t("Not given"), format_func=t, **kwargs)

    with st.expander(t("More deal details (optional)"), expanded=st.session_state.get("deal_open", False)):
        a, b = st.columns(2)
        with a:
            st.text_input(t("End user (if different from buyer)"), key="deal_end_user")
        with b:
            country_input("End-user country", "deal_end_user_country")
        st.text_area(t("Intended end use"), key="deal_end_use", height=80)
        a, b, c = st.columns(3)
        a.number_input(t("Quantity"), min_value=0.0, step=1.0, format="%g", value=None, key="deal_quantity")
        b.number_input(t("Order value"), min_value=0.0, step=100.0, format="%.2f", value=None, key="deal_order_value")
        with c:
            choice("Currency", engine.CURRENCIES, "deal_currency", accept_new_options=True)
        a, b = st.columns(2)
        with a:
            choice("Payment terms", engine.PAYMENT_TERMS, "deal_payment")
            country_input("Delivery address country", "deal_delivery_country")
            st.text_input(t("HS code or control list code"), key="deal_control_code", help=t("If known, for example 8525.89 or 6A003"))
            st.text_input(t("Buyer website"), key="deal_website")
        with b:
            choice("Incoterm", engine.INCOTERMS, "deal_incoterm")
            st.text_input(t("Freight forwarder name"), key="deal_forwarder")
            st.text_input(t("Buyer registration number"), key="deal_reg_number")
        st.radio(t("Has the buyer signed an end-user undertaking?"), engine.UNDERTAKING, horizontal=True, format_func=t,
                 key="deal_undertaking")
    return {key: st.session_state[f"deal_{key}"] for key in engine.DEAL_DEFAULTS}


with tab1:
    c1, c2 = st.columns(2)
    with c1:
        st.button(t("Load Ukrainian sample"), on_click=load_ukrainian_sample, icon="🇺🇦")
        has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
        with st.popover(t("Fill from buyer email"), icon="📋"):
            st.caption(t("Paste an email or order text in English, Ukrainian or Russian. It is sent to Anthropic, where Claude picks out the "
                         "order details. You review them before anything is checked."))
            email = st.text_area(t("Email or order text"), key="email_text", height=200)
            if st.button(t("Fill in the form"), type="primary", disabled=not has_key):
                if email.strip():
                    fill_from_email(email)
                else:
                    st.warning(t("Paste an email first."))
            if not has_key:
                st.caption(t("This needs an Anthropic API key."))
        show_filled()
        item = st.text_area(t("Item or parts list"), key="item")
        buyer = st.text_input(t("Buyer"), key="buyer")
        country = st.selectbox(t("Destination country"), engine.COUNTRIES, key="country",
                               accept_new_options=True, format_func=lambda c: country_name(c, lang),
                               help=t("Pick from the list, or type another country. Unlisted countries are ESCALATE at minimum."))
        notes = st.text_area(t("Order notes or buyer email"), key="notes")
        deal = deal_inputs()
        check_mode = st.radio(t("Mode"), ["Quick check", "Investigate"], horizontal=True, format_func=t, key="check_mode",
                              captions=[t("Fixed steps, a few seconds"), t("AI team with web research, up to 90 seconds")])
        go = st.button(t("Run check"), type="primary")
    go = st.session_state.pop("run_again", False) or go
    # A choice of company only counts for the name it was made for
    pick = st.session_state.get("pick")
    pick = pick if pick and pick["buyer"] == buyer else None
    if go and check_mode == "Quick check":
        with c2:
            show_export_result(run_quick_check(item, buyer, country, notes, pick=pick, deal=deal))
    elif go:
        result = run_investigation(item, buyer, country, notes, pick=pick, deal=deal)
        if result:
            show_export_result(result)

with tab2:
    c1, c2 = st.columns(2)
    with c1:
        company = st.text_input(t("Startup under diligence"), key="company")
        raw = st.text_area(
            t("Counterparties, one per line: name, country, role"),
            key="counterparties",
            height=150,
        )
        go2 = st.button(t("Run screen"), type="primary")
    with c2:
        if go2:
            rows = []
            for line in raw.splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3 and parts[0]:
                    rows.append((parts[0], parts[1], parts[2]))
            with st.spinner(t("Screening counterparties...")):
                r = engine.run_vc_screen(company, rows, lang)
            show_verdict(r["verdict"])
            show_warnings(r["warnings"])
            with st.container(border=True):
                st.markdown(f"**{t('What we could and couldn’t verify')}**")
                for found in zip(r["identities"], r["screens"], r["traces"], r["counterparty_countries"]):
                    st.markdown(f"**{plain(found[0]['query'])}**  \n" + check_lines(engine.verify_counterparty(*found, lang)))
            show_regulatory_basis(r["verdict"], checked_item=False)
            st.markdown(r["memo"])
            for trace in r["traces"]:
                if trace["findings"] or (trace.get("live") and trace["edges"]):
                    st.graphviz_chart(engine.ownership_dot(trace, lang))
                show_ownership_source(trace)
            with st.expander(t("Agent steps")):
                st.write(r["screens"])
                st.write(r["counterparty_countries"])

with tab3:
    st.write(t("Upload a CSV with the columns **name, country, role** to screen many companies at once."))
    upload = st.file_uploader(t("CSV file"), type="csv", key="upload")
    c1, c2 = st.columns([1, 4])
    go3 = c1.button(t("Run batch"), type="primary", disabled=upload is None)
    c2.download_button(t("Get sample CSV"), (engine.DATA / "sample_batch.csv").read_bytes(), "sample_batch.csv",
                       "text/csv", on_click="ignore")
    if go3:
        try:
            rows, problems = engine.parse_batch_csv(upload.getvalue(), lang)
        except ValueError as e:
            st.error(str(e))
            rows, problems = [], []
        if problems:
            st.warning(t("These lines were **not screened**:") + "  \n" + "  \n".join(problems), icon="⚠️")
        if rows:
            bar = st.progress(0.0)
            results = engine.run_batch(rows, lambda done, name: bar.progress(done / len(rows), t("Screening {name}", name=name)), lang)
            bar.empty()
            checks = [(row["Verdict"], row["Name"], row.pop("checks")) for row in results]
            table = pd.DataFrame(results)
            counts = table["Verdict"].value_counts()
            st.markdown("### " + " · ".join(f":{COLORS[v]}[{counts.get(v, 0)} {v}]" for v in engine.VERDICT_ORDER))
            st.dataframe(
                table.style.map(lambda v: f"color: {COLORS[v]}; font-weight: bold", subset=["Verdict"]),
                hide_index=True, column_config={
                    **{column: st.column_config.Column(t(column)) for column in table.columns},
                    "Reasons": st.column_config.TextColumn(t("Reasons"), width="large")})
            st.caption(t("Click a column header to sort. Goods are not checked here, only companies, owners and countries."))
            # A leading = + - @ would run as a formula when the file is opened in Excel
            safe = table.map(lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v)
            st.download_button(t("Download results as CSV"), safe.to_csv(index=False).encode("utf-8-sig"),
                               "exportguard_results.csv", "text/csv", on_click="ignore")
            with st.expander(t("What we could and couldn’t verify")):
                for verdict, name, found in checks:
                    st.markdown(f"**{plain(name)}** · :{COLORS[verdict]}[{verdict}]  \n" + check_lines(found))
            show_regulatory_basis(results[0]["Verdict"], checked_item=False)

st.divider()
st.caption(t("Decision support only. Not legal advice. Demo data must be verified against current UK and EU lists."))
st.caption(t("Sanctions data: {source}, licensed {licence} (non-commercial use).",
             source="[OpenSanctions](https://www.opensanctions.org)",
             licence="[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)"))
