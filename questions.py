"""Due-diligence questions to put to the buyer, built from what the check found. No AI call, so it always works."""
from i18n import tr
import engine

FLAG_WORDS = {
    "payment": ("cash", "crypto", "payment"),
    "reexport": ("re-export", "reexport", "forwarder"),
    "reseller": ("reseller", "trading"),
    "urgency": ("urgen",),
    "enduse": ("end use",),
}


def buyer_questions(r: dict, checks: list, lang: str = "en") -> list:
    """Return a list of (question, why) for an ESCALATE or STOP verdict."""
    t = lambda s, **v: tr(s, lang, **v)
    q = []
    statuses = {c["status"] for c in checks}
    flags = " ".join(str(f).lower() for f in r.get("flags", []))
    level = str(r.get("destination", {}).get("level", "")).upper()
    country = engine.country_name(r.get("destination", {}).get("country", ""), lang)

    q.append((t("Who is the final end user, and where exactly will the goods be installed and used?"),
              t("Export licences and end-user undertakings name the final end user, not just the buyer")))
    if r.get("classification", {}).get("controlled") is not False:
        q.append((t("Please describe the intended end use and confirm it is not military or for weapons of mass destruction. Will you sign an end-user undertaking?"),
                  t("The item may be on a control list, so a licence application needs this")))
    if "not_found" in statuses:
        q.append((t("Please send your company registration number, registered address and LEI, if you have one."),
                  t("We could not find the buyer in any public register")))
    if "opaque" in statuses or r.get("ownership", {}).get("findings"):
        q.append((t("Please provide your shareholder register and every beneficial owner holding 25% or more, directly or through other companies."),
                  t("The ownership chain is hidden or leads to a sanctioned party")))
    if "DIVERSION" in level or "UNVERIFIED" in level or level in (tr("DIVERSION RISK", "uk"), tr("UNVERIFIED", "uk")):
        q.append((t("Please confirm in writing that the goods will stay in {country} and will not be re-exported, in particular to Russia or Belarus.", country=country),
                  t("The destination is a known diversion route or is not in our risk data")))
    if any(w in flags for w in FLAG_WORDS["payment"]):
        q.append((t("Why do you need this payment method? Can you pay by bank transfer from an account in your company's own name?"),
                  t("Unusual payment terms are a classic warning sign")))
    if any(w in flags for w in FLAG_WORDS["reexport"] + FLAG_WORDS["reseller"]):
        q.append((t("Are you buying for your own use or for a customer? If for a customer, who are they and in which country?"),
                  t("Resellers and forwarders can hide the real destination")))
    if any(w in flags for w in FLAG_WORDS["urgency"]):
        q.append((t("What is driving the deadline for this order?"),
                  t("Unusual urgency can be a sign of pressure to skip checks")))
    return q[:6]
