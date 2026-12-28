# Production readiness

This repo is a working reference build with fictional data. Here is what it would take to run it at a real sponsor bank, and which parts are already built the way a bank would want them.

**Short version:** run it as a pilot alongside the people who do this work today. Don't drop it in as is.

## What is already production-shaped

| Design choice | Why it carries over |
|---|---|
| Checks and risk scoring are plain code | Results are repeatable, testable and explainable to an examiner. |
| Claude only plans, reads and writes | The model never decides what counts as a finding or how risky a partner is. |
| Evidence ledger with cited ids | Every finding traces to what a tool actually observed. |
| Findings tied to agreement clauses and rules | Reviewers see the obligation behind each item without looking it up. |
| BSA/AML owned by the BSA Officer, SAR confidentiality enforced | Matches how BSA/AML decisions are made and protected. |
| Append-only, hash-chained records with human sign-off | Nothing is edited after the fact, and high risk never closes without a named person. |
| Mock and live adapters behind one interface | Swapping fixtures for real systems doesn't touch the checks. |
| Agent SDK hooks that fail closed | Tool allowlists, sensitive-data screening and the audit trail live in code the model can't override, and a broken hook blocks the action instead of skipping the check. |
| Per-run spend cap | A runaway run stops at a set dollar amount instead of surprising finance. |

## What a bank would add

### 1. AI governance and model risk
- Add the agent to the model and AI inventory and route it through the bank's AI use approval.
- Independent validation under the bank's model risk policy (for example, the interagency model risk guidance, Federal Reserve SR 11-7 and OCC Bulletin 2011-12).
- An evaluation set built from past oversight records, with agreed pass bars for missed findings and false alarms.
- Ongoing monitoring: drift in findings per partner, reviewer overrides, cost and latency.

### 2. Data handling and the model provider
- Data classification for every input. BSA/AML alert data likely stays out of any external model: keep that check fully in code, or run the model inside the bank's own cloud tenancy with zero data retention.
- The model provider goes through third-party risk review: security reports, data processing terms, retention and subprocessors.
- No customer personal data in prompts unless policy allows it. Redact at the adapter, not in the prompt.

### 3. Systems and security
- Live connectors to the system of record, ticketing tool, project board and data warehouse, using service accounts with least privilege.
- Single sign-on and role-based access for reviewers. Secrets in a vault, never in environment files.
- Hosting in the bank's approved cloud, with network controls, encryption at rest and in transit, and vulnerability scanning in CI.

### 4. Audit trail and records
- Move the oversight log from SQLite to write-once storage, with retention set by the bank's records policy.
- Keep every model call's inputs, outputs and versions (prompt, model, rules file) with the record it produced.

### 5. Legal and compliance ownership
- Legal maps the real program agreements and Schedule B responsibilities. Compliance owns the rules file, thresholds and the mapping to regulations.
- Changes to rules, prompts and thresholds go through change control with sign-off.
- Upgrade the simpler checks: Regulation E detection by keywords becomes a classifier with reviewer feedback, and website review covers every product page, app store listings and social media, with screenshot archives.

### 6. Proof before reliance
- Run in parallel with human reviewers for 60 to 90 days. Measure misses, false alarms and time saved.
- Start with read-only outputs. Turn on ticket creation only after the parallel run meets the agreed bar.

### 7. The reviewer experience
- An approval queue in place of the command line: open records, evidence, one-click approve or reject with a reason, and automatic follow-up tickets with owners and due dates.
- Alerts for pending reviews, stuck remediation and agreement dates, routed to the right owners.

## Suggested rollout

| Phase | Scope | Exit criteria |
|---|---|---|
| 1. Shadow | Read-only checks on 1 to 2 partners, records reviewed but not relied on | Validation complete, eval bars met |
| 2. Parallel | All partners, side by side with human reviews | 60 to 90 days with agreed miss and false-alarm rates |
| 3. Assisted | Records feed the review queue; humans approve every high-risk item | Sign-off from compliance, BSA and model risk |
| 4. Steady state | Automated tickets, dashboards, quarterly revalidation | Ongoing monitoring in place |

_Regulatory references are cited for illustration. Not legal advice._
