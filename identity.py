"""Which company is this? Finds a name in GLEIF and Companies House, and never guesses between several.

find_company() returns (identity, start). identity is plain data for the app:
    "status"           "verified", "demo", "ambiguous", "not_found" or "failed" (registers could not be reached)
    "gleif"            "found", "not_found", "ambiguous", "failed" or "not_checked"
    "companies_house"  the same, or "no_key" or "not_uk"
    "name", "lei", "uk_number", "place"   the company, when verified
    "matches", "total"   up to three companies to choose from, and how many there are
start is what ownership_live.trace_live needs to begin at exactly this company, or None.
"""
import json
import logging
import os
from pathlib import Path

import requests

import ownership_live as registers

DEMO_COMPANIES = {name.casefold() for name in json.loads(
    (Path(__file__).parent / "data" / "demo_companies.json").read_text(encoding="utf-8"))["companies"]}
PAGE_SIZE, MAX_PAGES = 200, 5  # enough to see every "Siemens"
SHOWN = 3


def find_company(name: str, queries=(), pick: dict | None = None) -> tuple:
    """Look a company up. queries: other spellings to try, for example in Latin script.

    pick: the user's choice from an earlier "matches": {"lei": ..}, {"uk_number": ..} or {"none": True}.
    """
    identity = {"query": name, "status": "not_found", "gleif": "not_found", "matches": [], "total": 0,
                "companies_house": "not_found" if os.getenv("COMPANIES_HOUSE_API_KEY") else "no_key"}
    name = " ".join(name.split())
    if name.casefold() in DEMO_COMPANIES:
        return {**identity, "status": "demo", "gleif": "not_checked", "companies_house": "not_checked"}, None
    if not registers._split_form(name)[0]:
        return identity, None
    pick, queries = pick or {}, list(dict.fromkeys(filter(None, [name, *queries])))

    record = None
    if not pick.get("uk_number"):
        try:
            record, matches, total, unsure = _search_gleif(queries, pick.get("lei"))
            identity |= {"matches": matches, "total": total}
            identity["gleif"] = "found" if record else "ambiguous" if unsure else "not_found"
        except (requests.RequestException, AttributeError, KeyError, TypeError, ValueError) as e:
            logging.getLogger(__name__).warning("GLEIF: lookup failed (%s)", type(e).__name__)
            identity["gleif"] = "failed"
    if record:
        entity = record["attributes"]["entity"]
        is_uk = (entity.get("jurisdiction") or "").startswith("GB")
        identity |= {"status": "verified", "name": registers._gleif_name(record), "lei": record["id"], "place": _place(entity),
                     "uk_number": entity.get("registeredAs") if is_uk else None, "matches": [], "total": 0}
        if identity["companies_house"] != "no_key":
            identity["companies_house"] = "found" if identity["uk_number"] else "not_uk"
        return identity, {"record": record}

    if identity["companies_house"] != "no_key":
        try:
            company, matches = _search_uk(queries, pick.get("uk_number"))
            if company and identity["gleif"] != "ambiguous":
                identity |= {"status": "verified", "companies_house": "found", "name": company["name"], "lei": None,
                             "uk_number": company["uk_number"], "place": company["place"], "matches": [], "total": 0}
                return identity, {"uk_number": company["uk_number"]}
            if matches:
                # Suggestions from GLEIF that only start with the same words come after exact names
                exact = identity["matches"] if identity["gleif"] == "ambiguous" else []
                identity |= {"companies_house": "ambiguous", "total": (identity["total"] if exact else 0) + len(matches),
                             "matches": (exact[:SHOWN - 1] + matches)[:SHOWN]}
        except (requests.RequestException, AttributeError, KeyError, TypeError, ValueError) as e:
            logging.getLogger(__name__).warning("Companies House: lookup failed (%s)", type(e).__name__)
            identity["companies_house"] = "failed"

    if pick.get("none"):
        identity |= {"status": "not_found", "matches": [], "total": 0}
    elif "ambiguous" in (identity["gleif"], identity["companies_house"]):
        identity["status"] = "ambiguous"
    elif "failed" in (identity["gleif"], identity["companies_house"]):
        identity["status"] = "failed"
    return identity, None


def _place(entity: dict) -> str:
    address = entity.get("headquartersAddress") or entity.get("legalAddress") or {}
    return ", ".join(filter(None, [address.get("city"), address.get("country")]))


# ---------- GLEIF ----------
def _records(text: str) -> tuple:
    """({LEI: record} whose legal name contains these words, whether there were more than we read)."""
    found = {}
    for number in range(1, MAX_PAGES + 1):
        page = registers._get(f"{registers.GLEIF}/lei-records", params={
            "filter[entity.legalName]": text, "page[size]": PAGE_SIZE, "page[number]": number}) or {}
        found |= {r["id"]: r for r in page.get("data", [])}
        if number >= ((page.get("meta") or {}).get("pagination") or {}).get("lastPage", 1):
            return found, False
    return found, True


def _is_active(record: dict) -> bool:
    return record["attributes"]["entity"].get("status") == "ACTIVE"


def _is_group(record: dict) -> bool:
    """True if other companies report this one as their parent."""
    return "direct-children" in (record.get("relationships") or {})


def _rank(record: dict) -> tuple:
    """Sort key: active companies first, then parents of a group, then up-to-date and long-standing records."""
    registration = record["attributes"].get("registration") or {}
    return (not _is_active(record), not _is_group(record), registration.get("status") != "ISSUED",
            registration.get("initialRegistrationDate") or "9")


def _search_gleif(queries: list, lei: str | None) -> tuple:
    """(record, matches, total, whether the user has to choose)."""
    if lei:
        return registers._get(f"{registers.GLEIF}/lei-records/{lei}")["data"], [], 0, False
    suggestions = []
    for query in queries:
        record, same, near = _match(query)
        if record:
            return record, [], 0, False
        if same:
            return None, [_option(r) for r in same[:SHOWN]], len(same), True
        # "samsung" is the start of many names, so that is a choice. With a legal form it is only a suggestion.
        if near and not registers._split_form(query)[1]:
            return None, [_option(r) for r in near[:SHOWN]], len(near), True
        suggestions = suggestions or near
    return None, [_option(r) for r in suggestions[:SHOWN]], len(suggestions), False


def _option(record: dict) -> dict:
    return {"name": registers._gleif_name(record), "place": _place(record["attributes"]["entity"]), "lei": record["id"]}


def _match(query: str) -> tuple:
    """(the one company with this name, several with this name, others whose name starts the same)."""
    core, form = registers._split_form(query)
    if not core:
        return None, [], []
    # Words are matched as written, so "&" or a spelled-out legal form can need a search of its own
    long_forms = [f"{core} {long}" for long, short in registers.LEGAL_FORMS.items() if short == form]
    found, cut_off = {}, False
    for text in dict.fromkeys([core, query.replace(",", " "), *long_forms]):
        records, more = _records(text)
        found |= records
        cut_off |= more
        named = [(r, *registers._split_form(registers._gleif_name(r))) for r in found.values()]
        same = [r for r, c, _ in named if c == core]
        same = sorted([r for r in same if _is_active(r)] or same, key=_rank)
        fit = [r for r in same if not form or registers._split_form(registers._gleif_name(r))[1] == form]
        if fit:
            break
    if len(fit) == 1:
        # "Thales SA" is a small company in Lugano, but the buyer is more likely the THALES group
        bigger = [r for r in same if r is not fit[0] and _is_group(r) and not _is_group(fit[0])]
        if not bigger and (form or not cut_off):
            return fit[0], [], []
        return None, (bigger[:SHOWN - 1] + fit + [r for r in same if r not in fit and r not in bigger[:SHOWN - 1]]), []
    if fit:
        return None, fit, []
    near = [r for r, c, _ in named if c == core or c.startswith(core + " ")]
    return None, [], sorted([r for r in near if _is_active(r)], key=_rank)


# ---------- Companies House ----------
def _search_uk(queries: list, number: str | None) -> tuple:
    """(the one company with this name, the choices if there are several)."""
    if number:
        c = registers._ch_get(f"/company/{number}")
        return {"name": c["company_name"], "uk_number": number,
                "place": (c.get("registered_office_address") or {}).get("locality") or "UK"}, []
    for query in queries:
        core, form = registers._split_form(query)
        items = (registers._ch_get("/search/companies", q=query, items_per_page=50) or {}).get("items") or []
        same = [i for i in items if registers._split_form(i["title"])[0] == core
                and (not form or registers._split_form(i["title"])[1] == form)]
        same = [i for i in same if i.get("company_status") == "active"] or same
        options = [{"name": i["title"], "uk_number": i["company_number"],
                    "place": (i.get("address") or {}).get("locality") or "UK"} for i in same]
        if options:
            return (options[0] if len(options) == 1 else None), options
    return None, []
