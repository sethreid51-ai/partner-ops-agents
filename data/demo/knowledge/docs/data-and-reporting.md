# Data and reporting

### Q: What deposit data do we send each day?
A daily file or API feed of every deposit transaction: partner_id, date, txn_id, account_ref and
amount_usd. The bank reconciles it against its ledger to the cent.

### Q: When is the daily cutoff?
5:00pm Eastern. Transactions after cutoff belong to the next business day.

### Q: Can we get read-only access to ledger entries?
Yes. GET /ledger/entries returns entries straight from the core for one account, with an optional
since filter.
