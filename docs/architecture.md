# Architecture

## The four modules

```mermaid
flowchart LR
  subgraph Sources
    W[Partner websites]
    S[SLA metrics]
    T[Ticket queue]
    D[(Deposit records<br/>CSV or Databricks)]
    A[(BSA/AML queue)]
    PA[(Program agreements<br/>clauses, Schedule B, rules)]
    B[Project board]
    K[Docs, resolved tickets,<br/>API logs]
    O[OpenAPI spec]
  end

  subgraph Oversight agent
    C1[check_website]:::tool
    C2[check_sla]:::tool
    C3[check_tickets]:::tool
    C4[check_deposits]:::tool
    C5[check_bsa_aml]:::tool
    R[score_risk<br/>deterministic]:::tool
    WR[write_oversight_record<br/>validated]:::tool
    PL{{Planner<br/>Claude or scripted}}
  end

  W --> C1
  S --> C2
  T --> C3
  D --> C4
  A --> C5
  PL --> C1 & C2 & C3 & C4 & C5 --> EV[(Evidence ledger)]
  PA -. clause and rule tags .-> EV
  EV --> R --> WR
  WR --> LOG[(Oversight log<br/>hash-chained SQLite)]
  LOG --> HR[Human review<br/>approve or reject]
  HR --> LOG

  LOG --> H[Systems health check]
  T --> H
  B --> H
  H --> DG[Status digest]

  PA --> H
  PA --> KH
  PA --> SG
  K --> KH[Knowledge harvester] --> KB[(Partner FAQ<br/>BM25 index)]
  O --> KH
  O --> SG[Site generator]
  KB --> SG
  B --> SG
  SG --> SITE[Partner implementation site]

  classDef tool fill:#e6f4f1,stroke:#0f766e
```

## Oversight agent: one run

```mermaid
sequenceDiagram
  participant P as Planner (Claude)
  participant G as Guardrails (dispatch)
  participant C as Checks
  participant L as Evidence ledger
  participant DB as Oversight log
  P->>G: check_website / check_sla / check_tickets / check_deposits / check_bsa_aml (parallel)
  G->>C: run deterministic check
  C->>L: register what was observed
  C-->>P: findings + evidence ids + agreement clause and rule (page text quoted as data)
  P->>G: score_risk
  G-->>P: score and rating (code decides, model explains)
  P->>G: write_oversight_record(summary, follow_ups)
  G->>G: validate: cited ids exist, belong to this partner,<br/>every high finding has a follow-up,<br/>BSA/AML owned by the BSA Officer, no SAR disclosure
  alt invalid
    G-->>P: is_error with the exact problems
    P->>G: corrected record
  end
  G->>DB: append (prev hash + record hash)
  DB-->>P: recorded or pending_review
```

## Design decisions

| Decision | Why |
|---|---|
| Checks are plain code; Claude plans, reads and writes | Detection has to be repeatable and testable. Judgment and writing are where the model adds value. |
| Risk score computed by code, never by the model | A regulator can ask how a rating was reached. The answer is a formula, not a prompt. |
| Evidence ledger with ids | The model can only cite what a tool actually returned, so findings can't be invented. |
| Validation errors go back to the model | The agent fixes its own record instead of failing the run. The test suite plays this out with a fake model. |
| Hash-chained, append-only log | Edits or deletes break the chain and `partnerops oversight verify` catches it. Reviews and same-day reruns are new rows; a rerun supersedes, never overwrites. |
| High risk means `pending_review` | Nothing high risk closes without a named human. |
| Website text is quoted data | One demo partner hides instructions for AI reviewers in its page. The agent reports it as a finding. |
| Manual tool loop, strict tool schemas | Every call passes through one dispatch point for logging and permission checks. |
| Agent SDK planner with hooks | The same dispatch point, served over in-process MCP, with permissions, record screening and the audit chain enforced by SDK hooks that fail closed. One subagent per partner keeps reviews independent. |
| Offline scripted planner | The whole pipeline runs in CI and on a laptop with no API key, through the same tools and guardrails. |
| Findings map to agreement clauses and rules | Oversight is only as good as the obligation behind it. The compliance layer is data (YAML), so legal or compliance can update a clause without touching code. |
| BSA/AML stays internal | BSA evidence is marked confidential, BSA follow-ups must be owned by the BSA Officer, and the harvester drops anything that reveals a SAR or an alert id. |
| Mock and live adapters share one snapshot type | Health checks don't care whether data came from a fixture, Zendesk or monday.com. |
