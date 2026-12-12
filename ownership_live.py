"""Live ownership chains from GLEIF (free, no key) and Companies House (free key, UK only).

    from ownership_live import trace_live
    trace = trace_live("Jaguar Land Rover Automotive plc")

The result has the same shape as trace_ownership() in export-guard/engine.py:
    {"root", "nodes": {name: {...}}, "edges": [{"owner", "asset", "pct"}], "findings": [...]}
with these additions:
    edge["source"]         "GLEIF", "Companies House", or "GLEIF + Companies House"
    edge["relationship"]   what the source says the link is
    edge["pct_band"]       Companies House publishes bands, so pct is the bottom of the band
    node["opaque"]         True where the chain stops without reaching a person
    node["opaque_reason"]  why it stops, in plain English
    trace["opaque"]        the same stops as a list of {"name", "reason"}
    trace["screened"]      False if owners were not checked against sanctions lists
    trace["notes"]         lookups that were skipped or unclear

Three things to know before using it for a verdict:
- "opaque" is not "clean". A chain that stops should go to a person (ESCALATE), never to CLEAR.
- GLEIF has no percentages. It records who consolidates a company in their accounts, which is a form
  of control, so those links have pct None, effective_pct None and control True.
- Owners are screened only if you pass a screening function: trace_live(name, screen=engine.screen_entity).
  Otherwise "sanctioned" is None, meaning not checked, and "findings" is empty.

Run it directly to print chains:  python ownership_live.py "Leonardo S.p.A."
"""
import os
import re
import sys
import time
import unicodedata

import requests

GLEIF = "https://api.gleif.org/api/v1"
COMPANIES_HOUSE = "https://api.company-information.service.gov.uk"
TIMEOUT = 20
PAGE_SIZE = 100

# One short form per legal form, so "S.p.A." matches "SOCIETA' PER AZIONI"
LEGAL_FORMS = {
    "SOCIETA PER AZIONI": "SPA", "SOCIETA A RESPONSABILITA LIMITATA": "SRL",
    "PUBLIC LIMITED COMPANY": "PLC", "PRIVATE LIMITED": "PVT LTD", "LIMITED LIABILITY PARTNERSHIP": "LLP",
    "LIMITED LIABILITY COMPANY": "LLC", "LIMITED": "LTD", "INCORPORATED": "INC", "CORPORATION": "CORP",
    "GESELLSCHAFT MIT BESCHRANKTER HAFTUNG": "GMBH", "AKTIENGESELLSCHAFT": "AG", "AKTIEBOLAG": "AB",
    "SOCIETE ANONYME": "SA", "SOCIEDAD ANONIMA": "SA", "NAAMLOZE VENNOOTSCHAP": "NV",
    "BESLOTEN VENNOOTSCHAP": "BV", "PUBLIC JOINT STOCK COMPANY": "PJSC", "JOINT STOCK COMPANY": "JSC",
}
SHORT_FORMS = sorted({*LEGAL_FORMS.values(), "CO LTD", "CO", "KG", "SE", "AS", "ASA", "OY", "OYJ", "SAS", "SARL"},
                     key=len, reverse=True)

# Why a company reported no parent to GLEIF
GLEIF_REASONS = {
    "NO_KNOWN_PERSON": "it says no person or company is known to control it (for example, widely held shares)",
    "NATURAL_PERSONS": "it says it is controlled by individuals, who GLEIF does not name",
    "NON_CONSOLIDATING": "it says its owner does not prepare consolidated accounts covering it, and the owner is not named",
    "NO_LEI": "it says its parent has no LEI, so the parent is not named",
    "NON_PUBLIC": "it says its parent is not public information",
    "BINDING_LEGAL_COMMITMENTS": "it says legal commitments prevent it from naming its parent",
    "LEGAL_OBSTACLES": "it says the law prevents it from naming its parent",
    "CONSENT_NOT_OBTAINED": "it says its parent did not agree to be named",
    "DETRIMENT_NOT_EXCLUDED": "it says naming its parent could cause harm",
    "DISCLOSURE_DETRIMENTAL": "it says naming its parent could cause harm",
}


# ---------- Names ----------
def _normalise(name: str) -> str:
    """Upper case, no accents or punctuation, legal forms shortened."""
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).upper().replace("&", " AND ")
    text = re.sub(r"[.'’`]", "", text)
    text = " ".join(re.sub(r"[\W_]+", " ", text).split())
    for long, short in LEGAL_FORMS.items():
        text = re.sub(rf"\b{long}$", short, text)
    return text


def _split_form(name: str) -> tuple:
    """("LEONARDO", "SPA") for "Leonardo S.p.A."."""
    text = _normalise(name)
    for form in SHORT_FORMS:
        if text.endswith(" " + form):
            return text[: -len(form) - 1], form
    return text, ""


def _pick(name: str, candidates: list) -> tuple:
    """(match, problem) from [(candidate name, is_active, item)]. Never guesses between different companies."""
    core, form = _split_form(name)
    same = [c for c in candidates if _split_form(c[0])[0] == core and (not form or _split_form(c[0])[1] == form)]
    same = [c for c in same if c[1]] or same
    if len(same) == 1:
        return same[0][2], None
    if same:
        names = ", ".join(sorted({c[0] for c in same})[:5])
        return None, f"{len(same)} companies match this name, so none was chosen ({names})"
    return None, None


# ---------- Sources ----------
def _get(url: str, **kwargs) -> dict | None:
    """JSON from url, or None on 404. Waits once if rate limited. Raises requests.RequestException."""
    for attempt in range(2):
        r = requests.get(url, timeout=TIMEOUT, **kwargs)
        if r.status_code == 429 and attempt == 0:
            try:
                wait = int(r.headers.get("Retry-After", 5))
            except ValueError:
                wait = 5
            time.sleep(min(max(wait, 1), 30))
            continue
        break
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def _gleif_name(record: dict) -> str:
    """Legal name, or a Latin-script version if there is one, because sanctions screening works best on those."""
    entity = record["attributes"]["entity"]
    legal = entity["legalName"]["name"]
    others = [n["name"] for n in (entity.get("otherNames") or []) + (entity.get("transliteratedOtherNames") or [])]
    latin = [n for n in others if n and re.search(r"[A-Za-z]{2}", n)]
    return legal if re.search(r"[A-Za-z]{2}", legal) or not latin else latin[0]


def _find_lei(name: str) -> tuple:
    """(LEI record, problem). Both are None if GLEIF does not know the company."""
    core, form = _split_form(name)
    # GLEIF matches words, so a name typed with "S.p.A." also needs a search for the written-out form
    queries = [name.replace(",", " ")] + [f"{core} {long}" for long, short in LEGAL_FORMS.items() if short == form]
    found, cut_off = {}, False
    for query in dict.fromkeys(queries):
        page = _get(f"{GLEIF}/lei-records", params={"filter[entity.legalName]": query, "page[size]": PAGE_SIZE})
        data = (page or {}).get("data", [])
        cut_off |= ((page or {}).get("meta", {}).get("pagination") or {}).get("total", 0) > PAGE_SIZE
        found.update({r["id"]: r for r in data})
        match, problem = _pick(name, [(_gleif_name(r), r["attributes"]["entity"].get("status") == "ACTIVE", r)
                                      for r in found.values()])
        if match and not form and cut_off:
            return None, "too many companies have similar names, so add the legal form (such as Ltd or GmbH)"
        if match or problem:
            return match, problem
    return None, None


def _gleif_parent(record: dict, kind: str) -> tuple:
    """(parent record, reason there is none) for kind "direct-parent" or "ultimate-parent"."""
    links = ((record.get("relationships") or {}).get(kind) or {}).get("links") or {}
    if "lei-record" in links or "related" in links:
        parent = (_get(f"{GLEIF}/lei-records/{record['id']}/{kind}") or {}).get("data")
        if parent:
            return parent, None
    if "reporting-exception" in links:
        data = (_get(f"{GLEIF}/lei-records/{record['id']}/{kind}-reporting-exception") or {}).get("data") or {}
        code = (data.get("attributes") or {}).get("reason") or "UNKNOWN"
        return None, f"{GLEIF_REASONS.get(code, 'it gave a reason for not naming a parent')} [{code}]"
    return None, "it has not reported a parent"


def _ch_get(path: str, **params) -> dict | None:
    return _get(COMPANIES_HOUSE + path, params=params, auth=(os.environ["COMPANIES_HOUSE_API_KEY"], ""))


def _find_uk_number(name: str) -> tuple:
    """(company number, problem) from a Companies House name search."""
    items = (_ch_get("/search/companies", q=name, items_per_page=50) or {}).get("items") or []
    return _pick(name, [(i["title"], i.get("company_status") == "active", i["company_number"]) for i in items])


def _stake(natures: list) -> dict:
    """Percentage band and control from Companies House "natures of control" codes."""
    def band(prefix):
        found = [re.search(r"(\d+)-to-(\d+)-percent", n) for n in natures if n.startswith(prefix)]
        return max(((int(m[1]), int(m[2])) for m in found if m), default=None)

    shares, votes = band("ownership-of-shares"), band("voting-rights")
    text = {25: "more than 25%, up to 50%", 50: "more than 50%, less than 75%", 75: "75% or more"}
    appoints = any(n.startswith("right-to-appoint-and-remove") for n in natures)
    parts = ([f"shares: {text.get(shares[0], shares)}"] if shares else []) + (
        [f"votes: {text.get(votes[0], votes)}"] if votes else []) + (
        ["can appoint or remove most directors"] if appoints else []) + (
        ["significant influence or control"] if any(n.startswith("significant-influence") for n in natures) else [])
    return {"pct": float(shares[0]) if shares else None, "pct_band": text.get(shares[0]) if shares else None,
            "relationship": "; ".join(parts) or "person with significant control",
            "control": bool((shares and shares[0] >= 50) or (votes and votes[0] >= 50) or appoints)}


def _uk_owners(number: str) -> tuple:
    """(owners, reason there are none) from the register of people with significant control."""
    data = _ch_get(f"/company/{number}/persons-with-significant-control", items_per_page=100) or {}
    owners, hidden = [], False
    for p in data.get("items") or []:
        if p.get("ceased_on") or p.get("ceased"):
            continue
        if not p.get("name") or p.get("kind", "").startswith("super-secure"):
            hidden = True
            continue
        ident = p.get("identification") or {}
        reg = re.sub(r"\s", "", ident.get("registration_number") or "").upper()
        place = f"{ident.get('country_registered', '')} {ident.get('place_registered', '')}".lower()
        is_uk = re.search(r"united kingdom|england|wales|scotland|northern ireland|companies house|\buk\b", place)
        owners.append({"name": p["name"], "person": p.get("kind", "").startswith("individual"),
                       "uk_number": reg.zfill(8) if is_uk and re.fullmatch(r"\d{1,8}|[A-Z]{2}\d{6}", reg) else None,
                       **_stake(p.get("natures_of_control") or [])})
    if owners:
        return owners, "an owner's details are protected" if hidden else None
    return [], "an owner's details are protected" if hidden else "no active person with significant control is listed"


# ---------- The walk ----------
def _owners_of(ref: dict, notes: list) -> tuple:
    """(owners, ultimate parent record, reasons) for one company, from every source that covers it."""
    name, record, number = ref["name"], ref.get("record"), ref.get("uk_number")
    owners, ultimate, reasons = [], None, []

    try:
        if not record:
            record, problem = _find_lei(name)
            if not record:
                reasons.append(f"GLEIF: {problem or 'no company with this exact name'}")
        if record:
            entity = record["attributes"]["entity"]
            if (entity.get("jurisdiction") or "").startswith("GB"):
                number = number or entity.get("registeredAs")
                ref["is_uk"] = True
            ref["lei"] = record["id"]
            if (record["attributes"].get("registration") or {}).get("status") == "LAPSED":
                notes.append(f"{name}: its GLEIF record has lapsed, so it may be out of date")
            parent, why = _gleif_parent(record, "direct-parent")
            ultimate, _ = _gleif_parent(record, "ultimate-parent")
            if parent:
                owners.append({"name": _gleif_name(parent), "record": parent, "pct": None, "pct_band": None,
                               "control": True, "source": "GLEIF",
                               "relationship": "direct parent (consolidates it in its accounts)"})
            else:
                reasons.append(f"GLEIF: {why}")
    except requests.RequestException as e:
        reasons.append(f"GLEIF: lookup failed ({type(e).__name__})")

    uk_name = _split_form(name)[1] in {"LTD", "PLC", "LLP"}
    if not os.getenv("COMPANIES_HOUSE_API_KEY"):
        if number and ref.get("is_uk"):
            notes.append(f"{name}: UK company, but COMPANIES_HOUSE_API_KEY is not set, so its UK owners were not checked")
    elif number or (uk_name and not record):
        try:
            if not number:
                number, problem = _find_uk_number(name)
                if problem:
                    reasons.append(f"Companies House: {problem}")
            if number:
                uk, why = _uk_owners(number)
                if why:
                    reasons.append(f"Companies House: {why}")
                for o in uk:
                    twin = next((x for x in owners if _normalise(x["name"]) == _normalise(o["name"])), None)
                    if twin:  # both sources name the same owner
                        twin.update(pct=o["pct"], pct_band=o["pct_band"], uk_number=o["uk_number"],
                                    source="GLEIF + Companies House",
                                    relationship=f"{twin['relationship']}; {o['relationship']}")
                    else:
                        owners.append({**o, "source": "Companies House"})
        except requests.RequestException as e:
            reasons.append(f"Companies House: lookup failed ({type(e).__name__})")
    return owners, ultimate, reasons


def trace_live(company_name: str, max_depth: int = 3, *, screen=None, start: dict | None = None) -> dict:
    """Walk up the ownership chain using live registers. See the top of this file for the format.

    screen: optional function like engine.screen_entity(name) -> {"hits": [...]}, used on every company and owner.
    start: the exact company if it is already known, {"record": GLEIF record} or {"uk_number": number}. Skips the name search.
    Failed lookups do not raise: the chain is marked opaque there, with the reason.
    """
    nodes = {company_name: {"depth": 0, "effective_pct": 100.0, "path": [company_name], "control": True}}
    refs = {company_name: {"name": company_name, **(start or {})}}
    known = {_normalise(company_name): company_name}
    if (start or {}).get("record"):
        known[_normalise(_gleif_name(start["record"]))] = company_name
    edges, findings, notes, ultimates, queue = [], [], [], [], [company_name]

    def check(name):
        node = nodes[name]
        node["hits"] = screen(name)["hits"] if screen else []
        node["sanctioned"] = bool(node["hits"]) if screen else None
        node.update(opaque=False, opaque_reason=None)
        if node["sanctioned"] and node["depth"] > 0:
            eff = node["effective_pct"]
            findings.append({"owner": name, "path": node["path"], "controlling": node["control"],
                             "effective_pct": None if eff is None else round(eff, 1), "hits": node["hits"]})

    def add(owner, asset):
        """Record a link, and the owner too if it is new. Returns its name if it is new."""
        key = _normalise(owner["name"])
        name = known.get(key, owner["name"])
        if name == asset:
            return None
        edges.append({"owner": name, "asset": asset, "pct": owner["pct"], "pct_band": owner["pct_band"],
                      "source": owner["source"], "relationship": owner["relationship"]})
        if name in nodes:
            return None
        base = nodes[asset]
        known[key], refs[name] = name, owner
        nodes[name] = {
            "depth": base["depth"] + 1,
            "effective_pct": (None if owner["pct"] is None or base["effective_pct"] is None
                              else base["effective_pct"] * owner["pct"] / 100),
            "path": base["path"] + [name],
            "control": base["control"] and owner["control"],
        }
        return name

    def stop(name, reason):
        nodes[name].update(opaque=True, opaque_reason=reason)

    while queue:
        current = queue.pop(0)
        check(current)
        if refs[current].get("person"):
            continue  # a named person is the end of the chain, not a gap in it
        if nodes[current]["depth"] >= max_depth:
            stop(current, f"depth limit of {max_depth} reached, owners not looked up")
            continue
        owners, ultimate, reasons = _owners_of(refs[current], notes)
        if ultimate:
            ultimates.append((current, ultimate))
        queue += [new for new in (add(o, current) for o in owners) if new]
        if not owners:
            stop(current, "; ".join(reasons) or "no owner found")
        elif any("failed" in r or "protected" in r for r in reasons):
            notes.append(f"{current}: incomplete, {'; '.join(reasons)}")

    # An ultimate parent the walk did not reach, because of the depth limit or an unnamed company in between
    for asset, record in ultimates:
        if _normalise(_gleif_name(record)) in known:
            continue
        new = add({"name": _gleif_name(record), "record": record, "pct": None, "pct_band": None, "control": True,
                   "source": "GLEIF", "relationship": "ultimate parent (companies in between may be missing)"}, asset)
        if new:
            check(new)
            stop(new, "reported as the ultimate parent, owners above it not looked up")

    return {"root": company_name, "nodes": nodes, "edges": edges, "findings": findings,
            "opaque": [{"name": n, "reason": d["opaque_reason"]} for n, d in nodes.items() if d["opaque"]],
            "screened": screen is not None, "notes": list(dict.fromkeys(notes))}


def format_chain(trace: dict) -> str:
    """The trace as an indented text tree, owners below the companies they own."""
    lines, shown = [], set()

    def label(name):
        node = trace["nodes"][name]
        return name + ("  ** SANCTIONED **" if node["sanctioned"] else "")

    def walk(name, indent):
        if name in shown:
            return
        shown.add(name)
        node = trace["nodes"][name]
        for e in (e for e in trace["edges"] if e["asset"] == name):
            share = "" if e["pct_band"] else "; share not published"  # a band is already in the relationship text
            lines.append(f"{indent}<- {label(e['owner'])}  [{e['source']}: {e['relationship']}{share}]")
            walk(e["owner"], indent + "   ")
        if node["opaque"]:
            lines.append(f"{indent}<- opaque  [{node['opaque_reason']}]")

    lines.append(label(trace["root"]))
    walk(trace["root"], "   ")
    lines += [f"   note: {n}" for n in trace["notes"]]
    if not trace["screened"]:
        lines.append("   note: owners were not checked against sanctions lists")
    return "\n".join(lines)


if __name__ == "__main__":
    for company in sys.argv[1:] or ["SuperJet International S.p.A.", "Leonardo S.p.A.",
                                    "Jaguar Land Rover Automotive plc"]:
        print(format_chain(trace_live(company)), end="\n\n")
