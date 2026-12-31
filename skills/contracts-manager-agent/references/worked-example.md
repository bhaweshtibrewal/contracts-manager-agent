# Worked example (invented)

Company A is two people with an invoicing tool. Company B wants it for 9,000 a year and sends its own contract
(`scripts/sample/customer-contract.txt`). "Can I sign this by Friday?"

## What they get

**Not yet. Three clauses can end the company, each has its words in the mail below.**

1. **Section 9:** "Supplier's liability for breach of sections 6, 7 and 8 is unlimited." One lost laptop can cost more than you will ever earn.
2. **Section 5:** all software "made for Customer" is theirs. You could not sell your own tool any more.
3. **Section 2:** they pay "within ninety (90) days of receipt, and in any case only after written acceptance". No acceptance, no money.

Also: 12 hours to report a data problem, your host promises no time at all. They can leave with five days notice, you cannot.
Normal: three years of secrecy, no indirect damages, New York law.

> Hi <first name>,
>
> thank you for the contract. We would like to start soon. Six changes and we are there:
>
> 1. Section 9: "Each party's total liability under this agreement is limited to the fees paid and payable in the 12 months before the event."
> 2. Section 5: "Supplier keeps all rights in the software. Reports made only for Customer belong to Customer."
> 3. Section 2: "Invoices are payable within 30 days of the invoice date."
> 4. Section 2: "Payment does not depend on acceptance."
> 5. Section 7: 72 hours after an incident is confirmed, in place of 12.
> 6. Section 4: 30 days notice for both sides.
>
> Our lawyer reads the final version. Shall we talk for ten minutes on Wednesday?

**If they say no:** hold number 1 and 2. Trade 3: 60 days when they pay the year in advance. For data and secrecy the limit may go to 18,000, two years of fees.

**For the lawyer:** is the limit valid under New York law? Does section 8 still cost us more than the limit?

**The last day to cancel** is 30 January 2027 when the term ends on 31 March 2027. Put a reminder on 31 December.

## What ran before

```text
$ python3 scripts/clause_check.py scripts/sample/customer-contract.txt --ends 2027-03-31
LAST DAY TO CANCEL  30 Jan 2027 (60 days before 31 Mar 2027, line 9). Put a reminder on 31 Dec 2026. Read the line yourself.
7 dangerous passages, 9 of 15 clauses found.
```

It sees in section 4 that the customer leaves at any time and she only for a breach. It does not see that five days are too short. That is why every clause is also read by eye.
