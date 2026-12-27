"""Build a static partner implementation site from an OpenAPI spec.

Pages: overview, onboarding and go-live checklist, API reference (endpoints, webhooks, errors),
searchable FAQ from the knowledge harvester, and one implementation plan per partner that only
shows the APIs that partner uses. No framework: plain HTML and CSS so it can be hosted anywhere.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

from .. import llm
from ..compliance.agreements import Agreements, load_agreements
from ..config import Partner, Program

E = html.escape

CSS = """
:root{--ink:#14213d;--muted:#5c6b7a;--line:#e3e8ef;--bg:#f7f9fc;--card:#fff;--accent:#0f766e;--accent-soft:#e6f4f1;
--get:#1d4ed8;--post:#15803d;--warn:#b45309}
*{box-sizing:border-box}body{margin:0;font:15px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:var(--bg)}
header{background:var(--ink);color:#fff}header .wrap{display:flex;align-items:center;gap:24px;padding:14px 24px}
header .brand{font-weight:700;letter-spacing:.2px}header nav a{color:#cdd6e3;text-decoration:none;margin-right:16px;font-size:14px}
header nav a.on,header nav a:hover{color:#fff}.wrap{max-width:1080px;margin:0 auto;padding:28px 24px}
h1{font-size:28px;margin:0 0 6px}h2{font-size:20px;margin:32px 0 12px}h3{font-size:16px;margin:20px 0 8px}
.lede{color:var(--muted);max-width:720px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}.card h3{margin-top:0}
.pill{display:inline-block;font-size:12px;padding:2px 8px;border-radius:999px;background:var(--accent-soft);color:var(--accent);margin:2px 4px 2px 0}
.m{font:600 12px ui-monospace,Menlo,monospace;padding:2px 8px;border-radius:6px;color:#fff;margin-right:8px}.m.get{background:var(--get)}.m.post{background:var(--post)}
code,.mono{font-family:ui-monospace,Menlo,monospace;font-size:13px}table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{background:#eef2f7;font-size:13px}
.ep{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:12px 0}
.check li{list-style:none;margin:6px 0}.check li:before{content:"☐ ";color:var(--accent)}.check li.done:before{content:"☑ "}
input[type=search]{width:100%;padding:12px 14px;border:1px solid var(--line);border-radius:10px;font-size:15px;margin:8px 0 16px}
.faq{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin:10px 0}.faq h3{margin:0 0 6px}
.note{border-left:4px solid var(--warn);background:#fff7ed;padding:10px 14px;border-radius:6px}
footer{color:var(--muted);font-size:13px;border-top:1px solid var(--line);margin-top:40px}
"""

PAGES = [("index.html", "Overview"), ("onboarding.html", "Onboarding"), ("obligations.html", "Obligations"),
         ("reference.html", "API reference"), ("faq.html", "FAQ")]

FUNCTIONS = {"cip": "Customer identification (CIP/KYC)", "ofac_screening": "OFAC sanctions screening",
             "transaction_monitoring": "Transaction monitoring", "complaints_first_line": "Complaint handling, first line",
             "marketing_review": "Marketing review and approval"}


def build_obligations(ag: Agreements) -> str:
    out = [f"<h1>Program obligations</h1><p class='lede'>What the {E(ag.name)} asks of you, grouped by area, "
           "with the rules behind each section. The Bank's BSA Officer makes every suspicious activity decision.</p>"]
    for group, clauses in ag.by_group().items():
        rows = "".join(f"<tr><td>§{E(c.id)}</td><td><strong>{E(c.title)}</strong><br>{E(c.text)}</td>"
                       f"<td>{'<br>'.join(E(r) for r in ag.reg_names(c))}</td></tr>" for c in clauses)
        out.append(f"<h2>{E(group)}</h2><table><tr><th>Section</th><th>Obligation</th><th>Rules</th></tr>{rows}</table>")
    out.append("<p class='note'>Regulatory references are cited for illustration. Your program agreement and the "
               "Bank's compliance team are the source of truth. Not legal advice.</p>")
    return "".join(out)


def responsibilities_html(terms: dict) -> str:
    if not terms:
        return ""
    rows = "".join(f"<tr><td>{E(FUNCTIONS.get(k, k))}</td><td>{'Bank' if v == 'bank' else 'You'}</td></tr>"
                   for k, v in terms.get("schedule_b", {}).items())
    end = terms.get("renewed_through") or terms.get("term_ends")
    return (f"<h2>Your program agreement</h2><p>Agreement <code>{E(terms['agreement_id'])}</code>, in effect since "
            f"{E(terms['effective'])}, current term through {E(end)}. Delegated functions under Schedule B:</p>"
            f"<table><tr><th>Function</th><th>Performed by</th></tr>{rows}</table>"
            "<p>The Bank oversees every delegated function and can audit it (Agreement §8.1). See "
            "<a href='../obligations.html'>Program obligations</a> for the full list.</p>")


def page(title: str, active: str, body: str, spec: dict, depth: int = 0) -> str:
    up = "../" * depth
    nav = "".join(f'<a href="{up}{f}" class="{"on" if f == active else ""}">{E(n)}</a>' for f, n in PAGES)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{E(title)} · {E(spec["info"]["title"])}</title>'
            f'<link rel="stylesheet" href="{up}style.css"></head><body><header><div class="wrap">'
            f'<span class="brand">{E(spec["info"]["title"])} <span style="opacity:.6">v{E(spec["info"]["version"])}</span>'
            f'</span><nav>{nav}</nav></div></header><main class="wrap">{body}</main>'
            f'<footer><div class="wrap">Generated from the OpenAPI spec by partnerops. Fictional API for demo purposes.'
            f'</div></footer></body></html>')


def operations(spec: dict, tags: set[str] | None = None) -> list[tuple[str, str, dict]]:
    ops = []
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            if tags is None or set(op.get("tags", [])) & tags:
                ops.append((method, path, op))
    return ops


def resolve(spec: dict, ref: str) -> dict:
    node = spec
    for part in ref.lstrip("#/").split("/"):
        node = node[part]
    return node


def endpoint_html(spec: dict, method: str, path: str, op: dict) -> str:
    params = [resolve(spec, p["$ref"]) if "$ref" in p else p for p in op.get("parameters", [])]
    rows = "".join(f"<tr><td><code>{E(p['name'])}</code></td><td>{E(p['in'])}</td>"
                   f"<td>{'yes' if p.get('required') else 'no'}</td><td>{E(p.get('description', ''))}</td></tr>"
                   for p in params)
    body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {})
    if "$ref" in body:
        body = resolve(spec, body["$ref"])
    req = ", ".join(f"<code>{E(r)}</code>" for r in body.get("required", []))
    resp = "".join(f"<li><code>{E(c)}</code> {E(r['description'])}</li>" for c, r in op.get("responses", {}).items())
    return (f'<div class="ep" id="{E(op["operationId"])}"><div><span class="m {method}">{method.upper()}</span>'
            f'<code>{E(path)}</code></div><h3>{E(op["summary"])}</h3><p>{E(op.get("description", ""))}</p>'
            + (f"<table><tr><th>Parameter</th><th>In</th><th>Required</th><th>Notes</th></tr>{rows}</table>" if rows else "")
            + (f"<p><strong>Required body fields:</strong> {req}</p>" if req else "")
            + f"<p><strong>Responses</strong></p><ul>{resp}</ul></div>")


def build_overview(spec: dict, program: Program) -> str:
    servers = "".join(f"<tr><td>{E(s['description'])}</td><td><code>{E(s['url'])}</code></td></tr>" for s in spec["servers"])
    tags = "".join(f'<div class="card"><h3>{E(t["name"].title())}</h3><p>{E(t["description"])}</p>'
                   f'<a href="reference.html#tag-{E(t["name"])}">See endpoints</a></div>' for t in spec["tags"])
    partners = "".join(f'<div class="card"><h3>{E(p.name)}</h3><p>{E(p.product)}</p>'
                       + "".join(f'<span class="pill">{E(a)}</span>' for a in p.apis)
                       + f'<p><a href="partners/{p.id}.html">Implementation plan</a></p></div>' for p in program.partners)
    return (f"<h1>{E(spec['info']['title'])}</h1><p class='lede'>{E(spec['info']['description'])}</p>"
            f"<h2>Environments</h2><table><tr><th>Environment</th><th>Base URL</th></tr>{servers}</table>"
            f"<h2>What you can build</h2><div class='grid'>{tags}</div>"
            f"<h2>Partner implementation plans</h2><div class='grid'>{partners}</div>")


STAGES = [
    ("Due diligence", "Third-party risk review: legal entity, financials, information security, BSA/AML program, "
                      "complaint process and marketing. Ends with a signed program agreement."),
    ("Sandbox build", "Get sandbox keys, open a test account, wire up webhooks and idempotency."),
    ("Certification", "Run the go-live checklist with the bank's implementation, compliance and BSA teams."),
    ("Go-live", "Production keys, a limited launch, then full launch after 5 clean business days."),
    ("Live operations", "Daily oversight checks, monthly SLA review, quarterly business review."),
]


def build_onboarding(spec: dict) -> str:
    stages = "".join(f'<div class="card"><h3>{i}. {E(n)}</h3><p>{E(d)}</p></div>' for i, (n, d) in enumerate(STAGES, 1))
    checklist = "".join(f"<li>{E(c)}</li>" for c in spec.get("x-go-live-checklist", []))
    return (f"<h1>Onboarding</h1><p class='lede'>From signed agreement to live customers. Each stage has an owner "
            f"on both sides.</p><div class='grid'>{stages}</div><h2>Go-live checklist</h2><ul class='check'>{checklist}</ul>")


def build_reference(spec: dict) -> str:
    out = ["<h1>API reference</h1><p class='lede'>Every POST takes an <code>Idempotency-Key</code> header. "
           "Timestamps are UTC. Amounts are in US dollars.</p>"]
    for t in spec["tags"]:
        out.append(f'<h2 id="tag-{E(t["name"])}">{E(t["name"].title())}</h2><p>{E(t["description"])}</p>')
        out += [endpoint_html(spec, m, p, op) for m, p, op in operations(spec, {t["name"]})]
    ev = "".join(f"<tr><td><code>{E(e['name'])}</code></td><td>{E(e['description'])}</td></tr>" for e in spec.get("x-webhook-events", []))
    err = "".join(f"<tr><td><code>{E(e['code'])}</code></td><td>{e['http']}</td><td>{E(e['meaning'])}</td></tr>"
                  for e in spec.get("x-error-codes", []))
    out.append(f"<h2 id='webhooks'>Webhook events</h2><table><tr><th>Event</th><th>Meaning</th></tr>{ev}</table>")
    out.append(f"<h2 id='errors'>Error codes</h2><table><tr><th>Code</th><th>HTTP</th><th>Meaning</th></tr>{err}</table>")
    return "".join(out)


def build_faq(kb_data: dict | None) -> str:
    if not kb_data:
        return "<h1>FAQ</h1><p>Run <code>partnerops kb harvest</code> to build the knowledge base.</p>"
    entries = json.dumps([{k: e[k] for k in ("question", "answer", "topics", "lifecycle")} for e in kb_data["entries"]])
    entries = entries.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return ("<h1>Partner FAQ</h1><p class='lede'>Answers harvested from resolved tickets, bank docs, API traffic "
            "and the API reference. Search by keyword, endpoint or error code.</p>"
            "<input type='search' id='q' placeholder='Try: limit_exceeded, cutoff, webhook, disclosure'>"
            "<div id='stages'></div><div id='list'></div><script>"
            f"const KB={entries};"
            """const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const list=document.getElementById('list'),q=document.getElementById('q');
function draw(){const t=q.value.toLowerCase().split(/\\s+/).filter(Boolean);
const hits=KB.map(e=>{const hay=(e.question+' '+e.answer+' '+e.topics.join(' ')).toLowerCase();
return [t.reduce((s,w)=>s+(hay.includes(w)?(e.question.toLowerCase().includes(w)?2:1):0),0),e]})
.filter(([s])=>!t.length||s>0).sort((a,b)=>b[0]-a[0]);
list.innerHTML=hits.map(([,e])=>`<div class="faq"><h3>${esc(e.question)}</h3><p>${esc(e.answer)}</p>`+
e.topics.map(x=>`<span class="pill">${esc(x)}</span>`).join('')+e.lifecycle.map(x=>`<span class="pill">${esc(x.replace('_',' '))}</span>`).join('')+'</div>').join('')||'<p>No matches.</p>';}
q.addEventListener('input',draw);draw();</script>""")


def partner_notes(partner: Partner, spec: dict, use_claude: bool) -> str:
    if use_claude:
        out = llm.structured_call(
            "You write a short implementation note for a fintech partner integrating with a bank's API. "
            "3 sentences: what to build first, the one thing teams most often get wrong for these APIs, "
            "and what the bank checks before go-live. Only use facts from the given spec excerpt.",
            json.dumps({"partner_product": partner.product, "apis": partner.apis,
                        "checklist": spec.get("x-go-live-checklist", []), "errors": spec.get("x-error-codes", [])}),
            {"type": "object", "additionalProperties": False, "required": ["note"], "properties": {"note": {"type": "string"}}},
            max_tokens=1500,
        )
        return out["note"]
    first = "accounts" if "accounts" in partner.apis else partner.apis[0]
    return (f"Start with {first}: open a sandbox account end to end before anything else. "
            "Make every POST idempotent, since retried requests without the same key are the most common "
            "launch issue. Before go-live the bank tests reconciliation, webhook signatures and your disclosures.")


def build_partner(partner: Partner, spec: dict, board: list[dict], kb_data: dict | None, use_claude: bool,
                  terms: dict | None = None) -> str:
    eps = "".join(endpoint_html(spec, m, p, op) for m, p, op in operations(spec, set(partner.apis)))
    items = [i for i in board if i.get("partner_id") == partner.id]
    ms = "".join(f"<tr><td>{E(i['name'])}</td><td>{E(i['status'])}</td><td>{E(i['due'])}</td></tr>" for i in items)
    faqs = [e for e in (kb_data or {}).get("entries", []) if "implementation" in e["lifecycle"]][:5]
    faq_html = "".join(f"<div class='faq'><h3>{E(e['question'])}</h3><p>{E(e['answer'])}</p></div>" for e in faqs)
    disc = "".join(f"<li><code>{E(d)}</code></li>" for d in partner.required_disclosures)
    return (f"<h1>{E(partner.name)} implementation plan</h1><p class='lede'>{E(partner.product)}. "
            f"APIs in scope: " + ", ".join(E(a) for a in partner.apis) + "</p>"
            f"<p class='note'>{E(partner_notes(partner, spec, use_claude))}</p>"
            + (f"<h2>Milestones</h2><table><tr><th>Milestone</th><th>Status</th><th>Due</th></tr>{ms}</table>" if ms else "")
            + responsibilities_html(terms or {})
            + f"<h2>Disclosures your site must show (Agreement §3.2)</h2><ul>{disc}</ul>"
            + f"<h2>Your endpoints</h2>{eps}"
            + (f"<h2>Common implementation questions</h2>{faq_html}" if faq_html else ""))


def build_site(spec: dict, program: Program, out_dir: Path, kb_data: dict | None = None,
               use_claude: bool = False) -> list[Path]:
    board_path = program.data_dir / "systems" / "monday.json"
    board = [i for b in json.loads(board_path.read_text())["boards"] for i in b["items"]] if board_path.exists() else []
    (out_dir / "partners").mkdir(parents=True, exist_ok=True)
    (out_dir / "style.css").write_text(CSS.strip() + "\n")
    ag = load_agreements(program.data_dir)
    written = []
    for fname, title, body in [("index.html", "Overview", build_overview(spec, program)),
                               ("onboarding.html", "Onboarding", build_onboarding(spec)),
                               ("obligations.html", "Obligations", build_obligations(ag)),
                               ("reference.html", "API reference", build_reference(spec)),
                               ("faq.html", "FAQ", build_faq(kb_data))]:
        (out_dir / fname).write_text(page(title, fname, body, spec))
        written.append(out_dir / fname)
    for p in program.partners:
        f = out_dir / "partners" / f"{p.id}.html"
        f.write_text(page(p.name, "", build_partner(p, spec, board, kb_data, use_claude, ag.partner(p.id)),
                          spec, depth=1))
        written.append(f)
    return written
