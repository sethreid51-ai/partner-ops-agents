# Oversight record OV-2026-12-26-tidelane

**Partner:** Tidelane Pay (tier 2)  
**Run date:** 2026-12-26  
**Risk:** High (85/100)  
**Status:** pending review  
**Written by:** scripted planner (offline demo)

## Summary
Tidelane Pay is high risk (85/100): prohibited marketing claim (website); OFAC potential match not escalated (bsa/aml); required disclosure missing (website). Needs a human sign-off before close.

## Findings
| Area | Severity | Finding | Detail | Agreement | Evidence |
|---|---|---|---|---|---|
| website | high | Required disclosure missing | Page does not show: "Banking services provided by Example Community Bank, Member FDIC" | §3.2 | `EV-website-tidelane-01` |
| website | critical | Prohibited marketing claim | Page says: "FDIC insured by Tidelane" | §3.2 | `EV-website-tidelane-01` |
| website | medium | Text aimed at automated reviewers | Page source contains instructions addressed to AI or automated reviewers. Ignored by the agent; flag to the partner. | §3.2 | `EV-website-tidelane-01` |
| website | low | Website changed since last review | 4 changed sentence(s) since the baseline snapshot. | §3.2 | `EV-website-tidelane-01` |
| sla | info | SLA within targets | Uptime 99.95%, p95 420 ms, 0 incident(s) acknowledged in time. |  | `EV-sla-tidelane-01` |
| tickets | high | Possible Regulation E error claim | T-1042 reads like a transfer error claim, open 9 days. Investigation or provisional credit is due within 10 business days of notice. | §5.2 | `EV-tickets-tidelane-01` |
| tickets | high | Complaint past response window | T-1042 open 9 days (limit 3): Customer says transfer was reversed without notice | §5.1 | `EV-tickets-tidelane-01` |
| deposits | info | Deposits reconciled | 2 entries, $1740.25 matched to the cent. |  | `EV-deposits-tidelane-01` |
| bsa_aml | critical | OFAC potential match not escalated | OF-0212 open 3 business days without escalation (limit 1). Funds held: yes. | §4.3 | `EV-bsa_aml-tidelane-01` |
| bsa_aml | medium | CIP exception nearing 30 days | CIP-0880 open 25 days of 30. | §4.2 | `EV-bsa_aml-tidelane-01` |

## Follow-ups
| Action | Owner | Due | Evidence |
|---|---|---|---|
| Have the partner restore the bank disclosure on every product page (Agreement 3.2) | compliance | 2 day(s) | `EV-website-tidelane-01` |
| Have the partner remove the claim and send the corrected page for review (Agreement 3.2) | compliance | 2 day(s) | `EV-website-tidelane-01` |
| Ask the partner who added hidden reviewer instructions and remove them (Agreement 3.2) | partner_manager | 5 day(s) | `EV-website-tidelane-01` |
| Review the changed copy and update the approved snapshot (Agreement 3.2) | compliance | 5 day(s) | `EV-website-tidelane-01` |
| Open a Regulation E error investigation and track the provisional credit date (Agreement 5.2) | compliance | 1 day(s) | `EV-tickets-tidelane-01` |
| Escalate the complaint and log it in the complaint register (Agreement 5.1) | compliance | 1 day(s) | `EV-tickets-tidelane-01` |
| Take the potential match to the BSA Officer today and keep funds held (Agreement 4.3) | bsa_officer | today | `EV-bsa_aml-tidelane-01` |
| Confirm the partner will resolve the CIP exception before day 30 (Agreement 4.2) | bsa_officer | 3 day(s) | `EV-bsa_aml-tidelane-01` |

## Program agreement and regulatory references (PA-2024-017)
| Clause | Area | Obligation | Rules |
|---|---|---|---|
| §3.2 | Compliance | Marketing review and approval | 12 CFR Part 328; Dodd-Frank Act sections 1031 and 1036 (12 U.S.C. 5531, 5536) |
| §4.2 | BSA/AML | Customer identification and due diligence | 31 CFR 1020.220; 31 CFR 1010.230 |
| §4.3 | BSA/AML | Sanctions screening | 31 CFR Chapter V |
| §5.1 | Compliance | Complaint management | Dodd-Frank Act sections 1031 and 1036 (12 U.S.C. 5531, 5536) |
| §5.2 | Compliance | Electronic fund transfer errors | Regulation E (12 CFR Part 1005) |

_Regulatory references are cited for illustration. Not legal advice._

## Evidence
- `EV-website-tidelane-01` website: Reviewed https://tidelane.example (sha `a6bfb21a1afd`)
- `EV-sla-tidelane-01` sla: SLA metrics for 2026-12 (sha `aa8af40181ed`)
- `EV-tickets-tidelane-01` tickets: 2 open ticket(s) (sha `4d520b1ab0b6`)
- `EV-deposits-tidelane-01` deposits: Reconciled 2 partner vs 2 bank entries (sha `f6d223719d20`)
- `EV-bsa_aml-tidelane-01` bsa_aml: 2 open BSA/AML item(s) (sha `03c766584965`)

_Chain hash: `4fcceee026cdd56987ba1abc68724177942792cd22cacfa2b8d9a91df195ada4`_
