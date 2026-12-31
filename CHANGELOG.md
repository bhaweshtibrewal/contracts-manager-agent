# Changelog

All notable changes to Contracts manager are listed here. Versions follow semantic versioning.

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
