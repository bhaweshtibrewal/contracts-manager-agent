# Worked example: a customer's own contract, then a liability-cap request

Everything here is invented.

## Part 1: "sign this by Friday"

Company A is two people with an invoicing tool. Company B wants it for 9,000 a year and sends its own contract.

```text
$ python3 scripts/clause_check.py scripts/sample/customer-contract.txt --ends 2027-03-31
Read: customer-contract.txt, 235 words, 11 paragraphs. Not legal advice.

READ THESE FIRST
  No limit (row 1 of the playbook), line 25
    "Supplier's liability for breach of sections 6, 7 and 8 is unlimited."
  They pay when they like it (row 4 of the playbook), line 6
    "2. Fees. Customer pays each invoice within ninety (90) days of receipt, and in any case only after written acceptance of the services for that month."
  Slow payment (row 4 of the playbook), line 6
    "Customer pays each invoice within ninety (90) days of receipt, and in any case only after written acceptance of the services for that month."
  Your product becomes theirs (row 9 of the playbook), line 15
    "All software, reports and changes made for Customer under this agreement are work made for hire and belong to Customer."
  Breach notice in hours (row 10 of the playbook), line 20
    "Supplier notifies Customer of any security incident that affects personal data within 12 hours."
  Pays for everything (row 3 of the playbook), line 22
    "Supplier will defend, indemnify and hold harmless Customer from any and all claims arising from the services."

THE 15 CLAUSES
   2. Kinds of damage left out: line 25
   3. Indemnity: line 22
   4. Payment terms: line 6
   5. Term and renewal: line 6, 9
   6. Ending it early: line 12
   9. Who owns what: line 15
  10. Data and breach notice: line 20
  11. Confidentiality: line 18
  15. Law and court: line 28
  NOT FOUND, look yourself: 1. Liability cap, 7. Price changes, 8. Service levels, 12. Warranties, 13. Audit, 14. Handing the contract on

LAST DAY TO CANCEL  30 Jan 2027 (60 days before 31 Mar 2027, line 9). Put a reminder on 31 Dec 2026. Read the line yourself.

6 dangerous passages, 9 of 15 clauses found.
```

**What the agent gives back, before any question:**

| # | Their words | Position | Send this | If they say no |
|---|---|---|---|---|
| 1 | "Supplier's liability for breach of sections 6, 7 and 8 is unlimited." | Stop. There is no cap anywhere | "Each party's total liability under this agreement is limited to the fees paid and payable in the 12 months before the event." That is 9,000 | Two times, 18,000, for data and confidentiality |
| 9 | "All software, reports and changes made for Customer under this agreement are work made for hire" | Stop. Company A could no longer sell its own tool | "`<Supplier>` keeps all rights in the software" | Reports made only for them are theirs |
| 4 | "within ninety (90) days of receipt, and in any case only after written acceptance" | Stop, twice in one sentence | "Invoices are payable within 30 days of the invoice date. Payment does not depend on acceptance." | 60 days when the year is paid in advance |
| 3 | "any and all claims arising from the services" | Stop | The copyright claim only | A third person's claim after a breach Company A caused, under the cap |
| 10 | "within 12 hours" | Stop. The host of Company A promises no time at all | 72 hours after it is confirmed | 48 hours |

**What the script did not say and the reader added:** section 4 lets the customer leave on five days notice, while Company A cannot. The
script found the clause and no dangerous word in it. That is why every line of the 15 is read by eye.

**Kept as it is:** three years of confidentiality, no indirect damages, the law of New York. Three wishes and two trades are enough for one mail.

**Before it goes out:** a lawyer reads the five changes. The founder decides about number 1 herself. The last day to cancel goes into the
register the day it is signed.

## Part 2: a liability-cap request

Company B, a prospect, sent back our MSA with one change.

## The request

Company B's redline: "Each party's total liability is capped at five times the fees paid in the prior 12 months."

## Current clause (quoted)

"Each party's total liability is capped at the fees paid in the 12 months before the claim." (our MSA section 9.2,
read Tuesday)

## Playbook check

Standard: 1x fees. Fallback: up to 2x for data breach claims only. Five times for all claims is outside both. It goes
to the decision maker.

## Options memo

```text
DRAFT: not reviewed by a lawyer
Request: Company B asks for a 5x fees liability cap for all claims.
Option 1: Keep 1x. Risk: Company B may slow the deal or walk away.
Option 2: Offer the fallback, 2x for data breach claims only, 1x for the rest. Risk: higher exposure on breach claims;
  check our insurance covers 2x.
Option 3: Offer 2x for all claims in a signed enterprise agreement with a longer term. Risk: sets a precedent for
  other large deals.
Recommendation for the decision maker: option 2. It stays inside our fallback. Ask Company B first if data breach is their real worry.
Needs: decision maker's choice, then lawyer review of the final words.
```

## After the decision

The decision maker picked option 2. A redline note was written for section 9.2. The playbook row got a dated note:
"Company B, fallback offered and accepted." The account executive relayed only the approved wording.
