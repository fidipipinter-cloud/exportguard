"""Compliance record: a printable, timestamped audit file for one export check.
Export control rules require exporters to keep records, so every check can be saved and signed off by a person."""
import hashlib
import html
import json
import re
from datetime import datetime, timezone

import engine
from i18n import tr

STATUS = {"verified": ("Verified", "#1a7f37"), "risk": ("Risk found", "#c62828"), "not_found": ("Not found", "#b26a00"),
          "opaque": ("Opaque", "#b26a00"), "demo": ("Demo record", "#666"), "not_checked": ("Not checked", "#666")}
VERDICT_COLOUR = {"STOP": "#c62828", "ESCALATE": "#b26a00", "CLEAR": "#1a7f37"}


def _clean(text: str) -> str:
    """Streamlit markdown to plain text."""
    text = re.sub(r":[a-z]+(?:-badge)?\[([^\]]*)\]", r"\1", str(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = text.replace("&emsp;", " ")
    return text


def case_id(r: dict, when: datetime) -> str:
    seed = json.dumps([r.get("item"), r.get("buyer"), r["destination"].get("country"), when.isoformat()], default=str)
    return "EG-" + when.strftime("%Y%m%d") + "-" + hashlib.sha1(seed.encode()).hexdigest()[:6].upper()


def build_record(r: dict, checks: list, basis: list, lang: str = "en", notes: str = "") -> tuple:
    """Return (filename, html_bytes)."""
    t = lambda s, **v: tr(s, lang, **v)
    e = lambda s: html.escape(_clean(s))
    when = datetime.now(timezone.utc)
    cid = case_id(r, when)
    v = r["verdict"]
    rows = "".join(
        f"<tr><td style='color:{STATUS.get(c['status'], ('', '#666'))[1]};font-weight:600;white-space:nowrap'>"
        f"{e(t(STATUS.get(c['status'], (c['status'], ''))[0]))}</td><td>{e(c['text'])}</td></tr>" for c in checks)
    edges = r.get("ownership", {}).get("edges", [])
    chain = "".join(
        f"<li>{e(x['owner'])} → {e(x['asset'])}"
        + (f" ({x['pct']:g}%)" if isinstance(x.get('pct'), (int, float)) else "")
        + (f" <span class='muted'>[{e(x['source'])}]</span>" if x.get("source") else "") + "</li>" for x in edges
    ) or f"<li class='muted'>{e(t('No ownership records found for this buyer.'))}</li>"
    rules = "".join(f"<li><b>{e(rule)}</b><br><span class='muted'>{e(used)}</span></li>" for rule, used in basis)
    sources = "".join(f"<li><a href='{html.escape(s['url'])}'>{e(s['title'])}</a></li>" for s in r.get("sources", []))
    dest = r["destination"]
    deal = "".join(f"<tr><td class='muted'>{e(label)}</td><td>{e(value)}</td></tr>"
                   for label, value in engine.describe_deal(engine.deal_of(r)["fields"], lang))
    doc = f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{cid}</title>
<style>body{{font:14px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:820px;margin:32px auto;color:#111;padding:0 20px}}
h1{{font-size:22px;margin:0}}h2{{font-size:15px;margin:26px 0 8px;border-bottom:1px solid #ddd;padding-bottom:4px}}
table{{border-collapse:collapse;width:100%}}td{{padding:5px 8px;border-bottom:1px solid #eee;vertical-align:top}}
.muted{{color:#666}}.verdict{{font-size:26px;font-weight:800;color:{VERDICT_COLOUR.get(v, '#111')}}}
.box{{border:1px solid #ccc;border-radius:6px;padding:14px;margin-top:10px}}pre{{white-space:pre-wrap;font:inherit}}
.sign td{{height:34px;border-bottom:1px solid #999}}@media print{{a{{color:#111}}}}</style></head><body>
<div style="display:flex;justify-content:space-between;align-items:flex-end">
<div><h1>ExportGuard · {e(t('Compliance record'))}</h1><div class="muted">{e(t('Case'))} {cid}</div></div>
<div class="muted" style="text-align:right">{when.strftime('%d %b %Y, %H:%M UTC')}</div></div>
<h2>{e(t('Order'))}</h2><table>
<tr><td class="muted">{e(t('Item'))}</td><td>{e(r.get('item', ''))}</td></tr>
<tr><td class="muted">{e(t('Buyer'))}</td><td>{e(r.get('buyer', ''))}</td></tr>
<tr><td class="muted">{e(t('Destination'))}</td><td>{e(dest.get('country', ''))} · {e(dest.get('level', ''))}</td></tr>
{f"<tr><td class='muted'>{e(t('Order notes'))}</td><td>{e(notes)}</td></tr>" if notes else ""}{deal}</table>
<h2>{e(t('Verdict'))}</h2><div class="verdict">{v}</div><div>{e(r.get('main_reason', ''))}</div>
<h2>{e(t('What we could and couldn’t verify'))}</h2><table>{rows}</table>
<h2>{e(t('Ownership chain'))}</h2><ul>{chain}</ul>
<h2>{e(t('Memo'))}</h2><div class="box"><pre>{e(r.get('memo', ''))}</pre></div>
<h2>{e(t('Regulatory basis'))}</h2><ul>{rules}</ul>
{f"<h2>{e(t('Web sources'))}</h2><ol>{sources}</ol>" if sources else ""}
<h2>{e(t('Human review and sign-off'))}</h2>
<table class="sign"><tr><td style="width:30%">{e(t('Reviewed by'))}</td><td></td></tr>
<tr><td>{e(t('Decision'))}</td><td class="muted">☐ {e(t('Proceed'))} &nbsp; ☐ {e(t('Apply for licence'))} &nbsp; ☐ {e(t('Request end-user certificate'))} &nbsp; ☐ {e(t('Block deal'))}</td></tr>
<tr><td>{e(t('Date and signature'))}</td><td></td></tr></table>
<p class="muted" style="margin-top:24px">{e(t('Decision support only, not legal advice. Keep this record with the order. Export control rules require exporters to keep records of controlled exports.'))}</p>
</body></html>"""
    return f"exportguard-{cid}.html", doc.encode("utf-8")
