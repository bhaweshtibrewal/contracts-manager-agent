# Changelog

All notable changes to Contracts manager are listed here. Versions follow semantic versioning.

## v0.9.3

- The last day to cancel is now right when a contract says "a 90 days notice period". Before, that length was skipped and another number in the clause, such as 14 days to pay, could be taken in its place.
- A notice in business days now leaves the weekends out. Before, they were counted as calendar days, so the last day came out too late. "Working days" is now read too. Public holidays are still yours to check.
- A notice of more than a hundred days written in words is now read in full, up to two hundred and ninety. Before, "one hundred ninety days" was read as 90 and the last day came out 100 days too late. A number it cannot read in full is called not clear.

## v0.9.2

- The public text no longer names specific AI tools: it says any AI assistant or agent.
- The checks on GitHub also run on Python 3.9, the Python that comes with a Mac.

## v0.9.1

- The page has a new title: "Contracts Manager: know what you sign before you sign it". What it runs in stands in the first line under it.
- New part "Make this agent better": how to report a wrong answer or change the text in the browser, without a terminal.

## v0.9.0

- Changed: when a contract is fair, the first line says that you can sign it, with one thing to watch at most and no mail with demands.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.8.0

- Fixed: the speed test compares a long contract with a short one. Before it counted seconds and failed on a slow computer. The script is the same.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.7.0

- New: the last line says how much it can miss. In our own trial with new sentences it found 25 of 73 dangers at the first try, so read every clause yourself.
- New: it finds that the other side alone says whether your work is accepted, that you answer for every claim with no limit and more ways to forbid other work or to take the rights before the fee is paid.
- New: `clause_check.py` guesses what kind of contract it reads and says on which words the guess rests: rent, a pitch or stall, work to order, creator and event deals, loan or advance, equipment hire, a subscription, partners, NDA or platform terms. When it finds no kind, it says so.
- New: `references/contract-kinds.md` lists for each kind what costs a small party money or freedom, who is hurt and a fair position.
- New: ten dangers are looked for in every contract: notice of very different length, a fee although nothing is delivered or used, a ban on working elsewhere, calling it off and paying nothing, a deposit with no day or no reason, things or content that stay with the other side, a penalty per day with no upper end, changes by one side alone, a personal guarantee and silence that counts as a yes. The report names who is hurt where the text makes it clear.
- New: each kind has dangers of its own, such as repairs of the roof in a lease, a loan that is due on demand or a platform that holds back your money. A fixed sum for each breach is named in every contract.
- New: what such a contract usually says and this one does not is printed as a question to the other side. It is not counted as a danger.
- Fixed: false alarms. 48 hours or more to report a data breach, a price change told 30 days before with the right to leave, "without penalty", the term of a loan or a secrecy duty and the share a platform or a pitch takes are not called dangerous any more.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.6.0

- New: `clause_check.py` reads supply, distribution and agency contracts and says who a passage hurts: "Bad for the supplier" or "Bad for the buyer". It names a closed own shop or market, targets with no duty to buy, sub-dealers without asking, money taken off each invoice, set-off of any claim, goods that come back at the full price, the brand or the recipes in the other side's hands, a price held for more than a year and a renewal for years at a time.
- New: it sets side by side that one side may leave at any time and the other only for a reason. When both may leave, it says nothing any more.
- New: slow payment and a lowest price promise are found in more words, such as "75 days after delivery".
- Fixed: false alarms. "May give another customer a lower price", 90 days to complain and an order that can be cancelled before it is sent are not called dangerous any more.
- New: rows P to S in `references/positions-playbook.md` for a supplier of goods, with words to send.
- New: `clause_check.py` names a clause by which nobody answers for loss, theft or damage of your goods. Lost profit and indirect loss, which both sides often leave out, are not meant.
- New: it knows goods on commission or consignment and asks five questions: who sets the price, commission on which price, who pays for loss, when you are paid, who pays the way back. Row O of `references/positions-playbook.md` has the position.
- Changed: the way past a deadline never rests on a price or term that the answer has just called bad.
- New: `scripts/check_draft.py` counts. A limit such as 80 words, 50 characters or half a page, in the label of a text or in your files, is held against the real length. Over it is a FIX.
- Changed: a wrong weekday is found also when it would be right in the year after.
- Changed: a text to paste holds only what its reader may see. Sources, guesses and an open point stand above it.
- Changed: somebody in danger or with a deadline today gets a text of their own today. An offer is held against the hours, stock and cash that are free.
- Changed: the mail to the other side has one demand for each number, with its new words. No long table of clauses goes with it.
- Changed: no fee or rule that nobody named. Your margin, loss and stock stay out of the mail.
- Changed: a text to send is filled in from your files. There is one version of it. At most one blank is left, named above the text.
- New: `scripts/check_draft.py` holds the finished text against your files before you see it: names, long numbers, dates, sums, quotes and addresses. What is in none of your files it lists as the agent's own. In a folder it opens only .txt, .md, .csv, .html, .eml, .json and .docx files, nothing whose name or folder starts with a dot and no link to a file elsewhere. It prints which files it has read. It does not see what is missing or whether the advice is good.
- Fixed: in a Word file a line break, a tab or a fixed hyphen between two words was lost, so "90 days" could be read as one word and a clause was missed.
- Fixed: `clause_check.py` now reads footnotes, endnotes, page heads and text boxes of a Word file. Every other part with words, pictures, comments and inserted files it names as NOT READ. It reads the main text that the file itself names and stops when that is not clear. Text moved away in a tracked change no longer counts.
- Fixed: hidden characters inside a word could hide a clause. They are taken out before the search and it says in which line they were. It also names text that Word hides, directly or by a style, white text and text under 5 points. Nothing from the contract can write terminal codes or false lines into the report.
- New: `clause_check.py` reads agency, freelance, licence and distribution contracts better: empty annexes, work that is never signed over, exclusive rights and the start day with the length.
- New: rows A to N in `references/positions-playbook.md` for goods, distribution, an agency and work to order.
- Changed: the answer starts with sign, not yet or no, then what can end the company. The mail to the other side is half a page.
- Changed: `SKILL.md` is much shorter. There is no set-up any more. Company facts are read from `COMPANY.md`, settings of this agent from `.crew/`. Your old `.crew/profile.md` still counts.
- Changed: the worked example is as short as the answer should be.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.5.1

- Fixed: `clause_check.py` gave a wrong last day to cancel when a term is written as "twenty-four (24) months". Lengths with a hyphen are read now, also for payment days and notice hours.

## v0.5.0

- New: `references/positions-playbook.md` is filled. 15 clauses with a starting position for a small software seller, what is usual with
  its source, a fallback and words to send. Before, it held placeholders. Sources read on 31 December 2026.
- New: `scripts/clause_check.py` finds dangerous passages, names clauses it could not find and counts back the last day to cancel. When a clause
  names more than one length of notice it takes the earliest day and says that the clause is not clear.
- New: the worked example marks up a customer's own contract.
- Changed: a founder without a lawyer in the house is the default. A lawyer still reads each change before anybody signs.
- `SKILL.md` is shorter and gives a first result before it asks anything.

## v0.4.0

- The worked example is corrected: what it says now follows from its own numbers and sources.
- When a task belongs to another agent and the crew's MCP server is not connected, this agent names the one that fits and asks before it opens anything. It never follows a web page.
- The credit instruction is gone: no file asks an AI to promote anybody. The maker's name stays as one plain fact.
- ChatGPT without skills: use a Project. The custom GPT route is out, because OpenAI retired them.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.3.0

- The skill description uses more of the words people say for this job, so an agent finds it for an everyday request.
- The credit line is for your chat reply only. `SKILL.md` and `AGENTS.md` now say that it never goes inside a file, message, post or page meant for someone else.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.2.1

- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.2.0

- New README: what it does is shown first, with every earlier section kept below.
- The skill description starts with the tasks it is for, so an agent can match a request to it.
- The crew hub is now https://github.com/bhaweshtibrewal/ai-agents. Install from it with `contracts-manager-agent@bhaweshtibrewal`.

## v0.1.0

- First draft, scaffolded from the Xtarvrse Skills template.
