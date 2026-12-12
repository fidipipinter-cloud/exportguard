# ExportGuard

Agent that checks an export or a startup's counterparties against dual-use controls, sanctions lists and destination risk, then writes a compliance memo.

## Run (Mac terminal)

```
cd export-guard
pip3 install -r requirements.txt
streamlit run app.py
```

It opens in your browser and works offline with demo data straight away.

## Real sanctions lists, free and without a key

```
python3 fetch_sanctions.py
```

This shows the size (about 85 MB), asks, then saves the OpenSanctions "sanctions" collection into `data/`. The app uses it automatically and the mode bar changes from "demo" to "real OpenSanctions data". Run it again to refresh the lists, and delete `data/targets.simple.csv` to go back to demo data. The fictional watchlist and ownership graph keep working either way.

A match found only on Chinese, Iranian or Russian counter-sanctions lists gives ESCALATE, not STOP.

Data: OpenSanctions, CC BY-NC 4.0. Commercial use needs a licence from OpenSanctions.

## Turn on AI and live ownership

```
export ANTHROPIC_API_KEY=sk-ant-...        # AI classification and memos
export OPENSANCTIONS_API_KEY=...           # live sanctions and ownership data, used instead of the file
streamlit run app.py
```

## What we could and couldn't verify

Every verdict has a panel that lists each check with a badge:

- **Verified** (green): found and checked
- **Risk found** (red): checked, and something was found, such as a sanctions match
- **Not found** and **Opaque** (orange): no register knows it, or the register does not name the owner
- **Not checked** (grey): skipped, for example Companies House without a key
- **Demo record** (grey): a fictional demo company from `data/demo_companies.json`, not a real register entry

A company that is neither in GLEIF or Companies House nor a demo record is "identity not verified", which is at least ESCALATE. This also applies to each company in the VC and Batch tabs.

If a name fits several companies ("apple", "siemens"), the app shows the top three and asks which one you mean. Parents of a group come first. The VC and Batch tabs list them instead, so enter the full legal name there.

## Live company ownership

`ownership_live.py` looks owners up in GLEIF (free, no key) and, for UK companies, Companies House (free key):

```
export COMPANIES_HOUSE_API_KEY=...
```

- Every owner found is screened against the sanctions data
- If the registers find nothing, OpenSanctions (with a key) or the demo ownership data is used. Fictional demo companies are never looked up
- If a register knows the company but the chain stops without reaching a person, the verdict is at least ESCALATE. A company that says no one is known to control it (for example, a listed company with many shareholders) does not count as a stopped chain. Companies report this about themselves
- If the registers cannot be reached, a warning is shown and a real company is at least ESCALATE
- The company names you check are sent to these registers

## Two modes on the Export tab

- **Quick check**: the fixed steps below. Works offline.
- **Investigate**: needs an Anthropic API key. A Lead agent decides which specialists to call (Investigator, Sanctions, Ownership, Classifier, Licence), researches the buyer on the web, and writes a memo with numbered sources. It is capped at 10 tool calls and 90 seconds. The Lead can raise the verdict above what the fixed rules give, but never lower it. If anything fails, the Quick check runs instead.

Investigate sends the order details to Anthropic and searches the web for the buyer's name.

## More deal details and filling from an email

The expander "More deal details (optional)" on the Export tab takes the end user, end use, quantity and value, payment terms, delivery country, forwarder, Incoterm, HS or control list code, buyer website and registration number, and whether an end-user undertaking is signed. These details can raise the verdict but never lower it:

- The end user gets the same checks as the buyer: identity, sanctions and owners. The forwarder is screened against sanctions lists only
- The end-user and delivery countries are checked like the destination. A country that differs from the destination is a warning sign
- Cash, crypto or a third-party payer, a refused undertaking, a military end use, a control list code, or a UK registration number that does not match the register are warning signs, so at least ESCALATE
- Quantity, value and website are recorded but not checked, and the results say so

"Fill from buyer email" needs an Anthropic API key. Paste an email in English, Ukrainian or Russian and Claude fills in what the text states, including the item, buyer and destination. Nothing is checked until you review the form and press "Run check". The email text is sent to Anthropic.

## English and Ukrainian

The toggle at the top switches the whole page, including memos, agent cards, drafted emails and licence steps. Control codes, company names and legal citations stay as they are. Switching clears results on screen, so run the check again afterwards.

The item, buyer and notes can be written in Ukrainian or Russian in either language setting:

- With an Anthropic API key, Claude translates the order first. If that fails, the verdict is at least ESCALATE
- Without a key, built-in transliteration and word lists are used, which catch less than Claude does
- Names are screened as written and in their Latin spellings. The VC and Batch tabs use built-in transliteration only

## Agent steps (Quick check)

1. Classify the item against UK and EU dual-use and Military List categories
2. Screen buyer or counterparties against sanctions lists
3. Hidden owner search, walking up to three levels of ownership and screening every owner. Live registers first, then demo data
4. Check destination for embargo or diversion risk. Countries missing from `data/destinations.json` are UNVERIFIED
5. Scan order notes for end-use red flags
6. Verdict (STOP, ESCALATE, CLEAR) and memo. An UNVERIFIED country or a failed AI classification is always at least ESCALATE

## Demo script

- THE WOW: Export tab, default inputs (drone flight controller, Baltic Precision Trading OU, Estonia, no notes). The buyer is clean on a direct screen, but the agent finds a sanctioned person two levels up controlling it through majority stakes, and draws the chain in red: STOP
- Direct hit: same tab, buyer "Volkov Trade Solutions LLC", country "Kazakhstan", notes "Urgent, will pay cash": STOP (sanctioned fictional buyer, diversion route, red flags)
- Clean order: same tab, item "office chairs", buyer "Warsaw Furniture Sp. z o.o.", country "Poland", no notes: CLEAR
- Controlled item: same tab, default drone item, buyer "Warsaw Robotics Sp. z o.o.", country "Poland", no notes: ESCALATE (owners are clean, but the item still needs classification)
- Unknown country: the clean order again, but type "Brazil" as the country: ESCALATE (destination is UNVERIFIED)
- Investigate: default inputs, choose "Investigate": the agent cards light up as they work, then STOP with a sourced memo
- Follow-up: press "Draft email to buyer" under an ESCALATE, or "Draft internal note" under a STOP
- Real data (after fetch_sanctions.py): the clean order again with buyer "Rosoboronexport": STOP
- Ukrainian: choose "Українська", press "Завантажити приклад українською" and run: ESCALATE (thermal cameras for Kazakhstan, cash and crypto, onward shipment, no end user named). Then draft the buyer email in Ukrainian
- Pick the company (needs internet): clean order with buyer "thales": ESCALATE with three companies to choose from. Press the right one and the check runs again
- Live ownership (needs internet): clean order with buyer "Jaguar Land Rover Automotive plc": ESCALATE (the register names its parent, but not who owns the parent)
- Batch tab: press "Get sample CSV", upload it and run: 5 STOP, 3 ESCALATE, 12 CLEAR
- VC tab, default inputs: STOP (the supplier is on the watchlist, and investor Caspian Logistics is controlled by a sanctioned person)

Demo watchlist entities are fictional. Decision support only, not legal advice.
