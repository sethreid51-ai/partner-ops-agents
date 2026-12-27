# Partner knowledge base

40 answers from 47 candidates (2 internal item(s) left out).

## Documentation gaps

- `rate_limited` (429) seen 3 time(s) on GET /statements: Undocumented error seen in production traffic. Add it to the API reference.

### What deposit data do we send each day?
A daily file or API feed of every deposit transaction: partner_id, date, txn_id, account_ref and amount_usd. The bank reconciles it against its ledger to the cent.

_Topics: banking, data, api · Stage: live_operations · Sources: doc:data-and-reporting.md_

### When is the daily cutoff?
5:00pm Eastern. Transactions after cutoff belong to the next business day.

_Topics: data · Stage: live_operations · Sources: doc:data-and-reporting.md_

### Can we get read-only access to ledger entries?
Yes. GET /ledger/entries returns entries straight from the core for one account, with an optional since filter.

_Topics: banking, data, api · Stage: due_diligence · Sources: doc:data-and-reporting.md_

### How often does the bank review our program?
Daily automated checks cover your website disclosures, SLA metrics, support tickets and deposit reconciliation. Tier 1 partners also get a quarterly review and an annual on-site.

_Topics: compliance, banking, oversight · Stage: due_diligence, live_operations · Sources: doc:oversight-faq.md_

### What SLA targets apply to our integration?
Monthly availability of 99.9%, p95 API latency under 800 ms, and acknowledgement of Sev1 and Sev2 incidents within 30 minutes.

_Topics: oversight, api · Stage: due_diligence, live_operations · Sources: doc:oversight-faq.md_

### What happens when a daily check finds an issue?
High and critical findings go to a human reviewer at the bank the same day. Your partner manager will open a follow-up with an owner and a due date.

_Topics: banking, oversight · Stage: due_diligence, live_operations · Sources: doc:oversight-faq.md_

### How fast do we need to respond to customer complaints?
Acknowledge within 1 business day and resolve or escalate within 3 business days. Log every complaint, even when it is resolved on first contact.

_Topics: compliance, oversight · Stage: live_operations · Sources: doc:oversight-faq.md_

### Our POST /transfers calls are coming back 422 limit_exceeded for customers under the daily limit. Why?
The daily limit is per customer across all rails, not per transfer. Book transfers count too. Check the customer's remaining limit with GET /accounts/{account_id} before sending. Reference: Transfer exceeds the program or customer limit. Seen 2 time(s) in the last week on POST /transfers.

_Topics: banking, api · Stage: implementation, live_operations · Sources: ticket:T-0912, ticket:T-1003, api_log:limit_exceeded_

### How long after a transfer.settled webhook does the balance show on the account?
Balances update in the same core transaction as the settlement, so GET /accounts/{account_id} reflects it immediately. If you cache balances, refresh on transfer.settled. Reference: Funds settled on the core ledger.

_Topics: banking, api · Stage: implementation, live_operations · Sources: ticket:T-0934, spec:webhook transfer.settled_

### We retried a POST /accounts after a timeout and got a 409. Did we open two accounts?
No. A 409 idempotency_conflict means the same Idempotency-Key was reused with a different body. Retry with the exact original body and the same key to get the original account back.

_Topics: banking, api · Stage: implementation · Sources: ticket:T-0951_

### What do we need to show on our website about the bank?
Every page that describes deposit products needs: Banking services provided by Example Community Bank, Member FDIC. Do not say your company is a bank or that you provide FDIC insurance. Send changed pages to the bank for review before launch.

_Topics: banking, oversight · Stage: due_diligence · Sources: ticket:T-0967_

### Our daily deposit total does not match the bank's number. How is the bank's number calculated?
The bank reconciles your reported transactions against /deposits/positions for the same date at end of day Eastern time. Breaks are usually amount mismatches or transactions posted after cutoff. Send the txn_ids and we will trace them.

_Topics: banking, data · Stage: live_operations · Sources: ticket:T-0989_

### Why do we get 503 core_unavailable around 1am?
The banking core runs its nightly batch between 1:00 and 1:30am Eastern. Retry with exponential backoff, and avoid scheduling payroll runs in that window. Reference: The banking core is in its nightly batch window. Retry with backoff. Seen 2 time(s) in the last week on POST /transfers.

_Topics: banking, api · Stage: live_operations · Sources: ticket:T-0995, api_log:core_unavailable_

### What does the program agreement require for marketing review and approval?
Partner submits all customer-facing materials that mention the Bank, deposit accounts or deposit insurance for Bank approval before use, and keeps the Bank's required disclosures on every such page. (Program Agreement §3.2. Related rules: 12 CFR Part 328; Dodd-Frank Act sections 1031 and 1036 (12 U.S.C. 5531, 5536).)

_Topics: legal, compliance, banking, oversight · Stage: due_diligence · Sources: agreement:§3.2_

### What does the program agreement require for rates and fees?
Partner advertises only the rates and fees on the Bank-approved rate sheet then in effect. (Program Agreement §3.4. Related rules: Regulation DD (12 CFR Part 1030).)

_Topics: legal, compliance, banking · Stage: due_diligence · Sources: agreement:§3.4, agreement:§8.4_

### What does the program agreement require for bsa/aml program and bsa officer?
The Bank's BSA/AML program governs the program. Partner performs the delegated functions in Schedule B under Bank oversight. All suspicious activity decisions rest with the Bank's BSA Officer. (Program Agreement §4.1. Related rules: Bank Secrecy Act (31 U.S.C. 5311 et seq.).)

_Topics: legal, bsa_aml, banking, oversight · Stage: due_diligence · Sources: agreement:§4.1_

### What does the program agreement require for customer identification and due diligence?
Every account holder is verified under the Bank's CIP before an account opens. Exceptions are resolved or the account is closed within 30 days. (Program Agreement §4.2. Related rules: 31 CFR 1020.220; 31 CFR 1010.230.)

_Topics: legal, bsa_aml, banking · Stage: due_diligence · Sources: agreement:§4.2_

### What does the program agreement require for sanctions screening?
Customers and counterparties are screened against OFAC lists at onboarding and on list updates. Potential matches are escalated to the Bank within 1 business day and funds are held until cleared. (Program Agreement §4.3. Related rules: 31 CFR Chapter V.)

_Topics: legal, bsa_aml, banking · Stage: due_diligence · Sources: agreement:§4.3_

### What does the program agreement require for transaction monitoring and referrals?
Monitoring alerts are dispositioned within 30 days. Unusual activity is referred to the Bank's BSA Officer within 5 business days of detection so the Bank can meet its SAR filing deadline. (Program Agreement §4.4. Related rules: 31 CFR 1020.320.)

_Topics: legal, bsa_aml, banking · Stage: due_diligence · Sources: agreement:§4.4_

### What does the program agreement require for sar confidentiality?
Partner never discloses whether a SAR was or may be filed, including in partner-facing materials and support replies. (Program Agreement §4.5. Related rules: 31 CFR 1020.320(e).)

_Topics: legal, bsa_aml, data · Stage: due_diligence · Sources: agreement:§4.5_

### What does the program agreement require for complaint management?
Partner logs every complaint, acknowledges within 1 business day, resolves or escalates within 3 business days, and shares the complaint log with the Bank monthly. (Program Agreement §5.1. Related rules: Dodd-Frank Act sections 1031 and 1036 (12 U.S.C. 5531, 5536).)

_Topics: legal, compliance, banking, oversight · Stage: due_diligence, live_operations · Sources: agreement:§5.1_

### What does the program agreement require for electronic fund transfer errors?
Error claims about electronic transfers follow Regulation E timelines, including investigation within 10 business days or provisional credit. (Program Agreement §5.2. Related rules: Regulation E (12 CFR Part 1005).)

_Topics: legal, compliance · Stage: due_diligence · Sources: agreement:§5.2_

### What does the program agreement require for service levels?
Partner maintains 99.9% monthly availability, p95 API latency under 800 ms and acknowledges Sev1 and Sev2 incidents within 30 minutes. Misses trigger a root cause analysis within 5 business days. (Program Agreement §6.1. Related rules: Interagency Guidance on Third-Party Relationships: Risk Management (2023).)

_Topics: legal, oversight, api · Stage: due_diligence, live_operations · Sources: agreement:§6.1_

### What does the program agreement require for daily reconciliation?
Partner reports all deposit activity daily by 5:00pm Eastern. Breaks are investigated with the Bank before the next business day's close. (Program Agreement §6.3. Related rules: Interagency Guidance on Third-Party Relationships: Risk Management (2023); 31 CFR 1010.430.)

_Topics: legal, banking, data · Stage: due_diligence, live_operations · Sources: agreement:§6.3_

### What does the program agreement require for audit and examination rights?
The Bank and its regulators may examine Partner's books, records, systems and facilities related to the program. (Program Agreement §8.1. Related rules: Interagency Guidance on Third-Party Relationships: Risk Management (2023).)

_Topics: legal, banking · Stage: due_diligence · Sources: agreement:§8.1_

### What does the program agreement require for termination for cause?
The Bank may suspend or terminate the program for an uncured material breach, including repeated compliance failures or regulatory direction. (Program Agreement §11.2. Related rules: Interagency Guidance on Third-Party Relationships: Risk Management (2023).)

_Topics: legal, banking · Stage: due_diligence · Sources: agreement:§11.2_

### Why do I get kyc_review_required (422)?
Identity checks need a human review. Seen 1 time(s) in the last week on POST /accounts.

_Topics: bsa_aml, banking, oversight, api · Stage: due_diligence, implementation · Sources: api_log:kyc_review_required_

### Why do I get idempotency_conflict (409)?
Same Idempotency-Key reused with a different body. Seen 1 time(s) in the last week on POST /accounts.

_Topics: banking, api · Stage: implementation · Sources: api_log:idempotency_conflict_

### How do I open a deposit account?
Call POST /accounts. Runs CIP/KYC checks, then books the account on the core. Idempotent on Idempotency-Key. Send an Idempotency-Key header; retries with the same key return the original result. Errors to handle: 409 Duplicate Idempotency-Key with a different body; 422 KYC needs review.

_Topics: bsa_aml, banking, oversight, api · Stage: due_diligence, implementation · Sources: spec:POST /accounts_

### How do I get an account and its balances?
Call GET /accounts/{account_id}. Get an account and its balances. Errors to handle: 404 Not found.

_Topics: banking, api · Stage: implementation · Sources: spec:GET /accounts/{account_id}_

### How do I get daily deposit positions by program?
Call GET /deposits/positions. End-of-day balances the bank uses for reconciliation against partner-reported totals.

_Topics: banking, data, api · Stage: implementation, live_operations · Sources: spec:GET /deposits/positions_

### How do I send an ACH or book transfer?
Call POST /transfers. Send an ACH or book transfer. Send an Idempotency-Key header; retries with the same key return the original result. Errors to handle: 422 Limit or risk rule blocked the transfer.

_Topics: banking, api · Stage: implementation, live_operations · Sources: spec:POST /transfers_

### How do I get transfer status?
Call GET /transfers/{transfer_id}. Get transfer status.

_Topics: api · Stage: implementation · Sources: spec:GET /transfers/{transfer_id}_

### How do I list statements for an account?
Call GET /statements. List statements for an account.

_Topics: banking, api · Stage: implementation · Sources: spec:GET /statements_

### How do I list ledger entries from the core?
Call GET /ledger/entries. List ledger entries from the core.

_Topics: data, api · Stage: implementation · Sources: spec:GET /ledger/entries_

### How do I subscribe to events?
Call POST /webhooks/subscriptions. Subscribe to events.

_Topics: api · Stage: implementation · Sources: spec:POST /webhooks/subscriptions_

### What does the account.opened webhook mean?
KYC passed and the account is live on the core.

_Topics: banking, api · Stage: implementation · Sources: spec:webhook account.opened_

### What does the account.kyc_review webhook mean?
KYC needs manual review before the account opens.

_Topics: banking, oversight, api · Stage: due_diligence, implementation · Sources: spec:webhook account.kyc_review_

### What does the transfer.returned webhook mean?
An ACH return came back. Includes the return code.

_Topics: api · Stage: implementation · Sources: spec:webhook transfer.returned_

### What does the deposit.position_posted webhook mean?
End-of-day deposit position is ready for reconciliation.

_Topics: banking, api · Stage: implementation · Sources: spec:webhook deposit.position_posted_
