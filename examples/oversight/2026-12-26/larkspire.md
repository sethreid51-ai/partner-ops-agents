# Oversight record OV-2026-12-26-larkspire

**Partner:** Larkspire Savings (tier 1)  
**Run date:** 2026-12-26  
**Risk:** High (94/100)  
**Status:** pending review  
**Written by:** scripted planner (offline demo)

## Summary
Larkspire Savings is high risk (94/100): monitoring alert past 30 days (bsa/aml); advertised rate differs from approved rate sheet (website); availability below SLA (sla). Needs a human sign-off before close.

## Findings
| Area | Severity | Finding | Detail | Agreement | Evidence |
|---|---|---|---|---|---|
| website | high | Advertised rate differs from approved rate sheet | Page advertises 4.10% APY; approved rate sheet says 4.00%. | §3.4 | `EV-website-larkspire-01` |
| sla | high | Availability below SLA | 99.71% vs 99.9% target (about 82 minutes over allowance). | §6.1 | `EV-sla-larkspire-01` |
| sla | medium | API latency above target | p95 1130 ms vs 800 ms target. | §6.1 | `EV-sla-larkspire-01` |
| sla | medium | Slow incident acknowledgement | Slowest Sev1/Sev2 acknowledgement took 55 min vs 30 min target. | §6.1 | `EV-sla-larkspire-01` |
| tickets | high | Open high-priority incident | T-1033 open 7 days: Interest accrual job failed for 118 accounts | §6.1 | `EV-tickets-larkspire-01` |
| deposits | high | Amount mismatch | 1 transaction(s) booked at a different amount: KS-55211 Net variance $1920.00. | §6.3 | `EV-deposits-larkspire-01` |
| deposits | high | Partner-reported deposit not on ledger | KS-55213 | §6.3 | `EV-deposits-larkspire-01` |
| deposits | medium | Ledger entry the partner did not report | KS-55299 | §6.3, §8.4 | `EV-deposits-larkspire-01` |
| bsa_aml | critical | Monitoring alert past 30 days | TM-5501 open 36 days. The Bank's SAR clock may already be running. | §4.4 | `EV-bsa_aml-larkspire-01` |
| bsa_aml | high | Unusual activity not referred to the Bank | TM-5501 not referred after 25 business days (limit 5). | §4.4, §4.1 | `EV-bsa_aml-larkspire-01` |

## Follow-ups
| Action | Owner | Due | Evidence |
|---|---|---|---|
| Have the partner correct the advertised APY to the approved rate sheet (Agreement 3.4) | compliance | 1 day(s) | `EV-website-larkspire-01` |
| Request an RCA and a remediation plan; assess SLA credits (Agreement 6.1) | partner_manager | 5 day(s) | `EV-sla-larkspire-01` |
| Open a performance review with partner engineering (Agreement 6.1) | engineering | 10 day(s) | `EV-sla-larkspire-01` |
| Re-confirm the partner's on-call path and escalation contacts (Agreement 6.1) | partner_manager | 5 day(s) | `EV-sla-larkspire-01` |
| Get an ETA and customer impact count from the partner (Agreement 6.1) | operations | 1 day(s) | `EV-tickets-larkspire-01` |
| Investigate the break with the partner and post a correcting entry if needed (Agreement 6.3) | finance | 1 day(s) | `EV-deposits-larkspire-01` |
| Trace the missing deposit through settlement (Agreement 6.3) | operations | 1 day(s) | `EV-deposits-larkspire-01` |
| Confirm the entry with the partner's ledger team (Agreement 6.3, 8.4) | finance | 2 day(s) | `EV-deposits-larkspire-01` |
| Escalate the aged alert to the BSA Officer for a SAR decision (Agreement 4.4) | bsa_officer | 1 day(s) | `EV-bsa_aml-larkspire-01` |
| Get the referral from the partner and log the detection date (Agreement 4.4, 4.1) | bsa_officer | 1 day(s) | `EV-bsa_aml-larkspire-01` |

## Program agreement and regulatory references (PA-2023-009)
| Clause | Area | Obligation | Rules |
|---|---|---|---|
| §3.4 | Compliance | Rates and fees | Regulation DD (12 CFR Part 1030) |
| §4.1 | BSA/AML | BSA/AML program and BSA officer | Bank Secrecy Act (31 U.S.C. 5311 et seq.) |
| §4.4 | BSA/AML | Transaction monitoring and referrals | 31 CFR 1020.320 |
| §6.1 | Operations | Service levels | Interagency Guidance on Third-Party Relationships: Risk Management (2023) |
| §6.3 | Operations | Daily reconciliation | Interagency Guidance on Third-Party Relationships: Risk Management (2023); 31 CFR 1010.430 |
| §8.4 | Legal | Recordkeeping | 31 CFR 1010.430 |

_Regulatory references are cited for illustration. Not legal advice._

## Evidence
- `EV-website-larkspire-01` website: Reviewed https://larkspire.example (sha `1d4e8e7dab14`)
- `EV-sla-larkspire-01` sla: SLA metrics for 2026-12 (sha `c2e6d7f2058e`)
- `EV-tickets-larkspire-01` tickets: 1 open ticket(s) (sha `31f6ddb2bbc7`)
- `EV-deposits-larkspire-01` deposits: Reconciled 4 partner vs 4 bank entries (sha `b23d171564d1`)
- `EV-bsa_aml-larkspire-01` bsa_aml: 2 open BSA/AML item(s) (sha `d6b43865a6d3`)

_Chain hash: `d4e49d4c01a78647d74befdeaf94beadd94d10f818d8bd36cacd8b0e381200d1`_
