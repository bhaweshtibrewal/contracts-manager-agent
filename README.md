<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.png">
  <img src="assets/header-light.png" alt="Contracts Manager Agent: A dated contract register and redline notes, drafts only. A free, open-source AI agent by Bhawesh Tibrewal." width="100%">
</picture>

# Contracts Manager Agent: AI contract review agent

<h3>The contracts manager that shows you the risk before you agree to a clause.</h3>

Works in Claude Code, ChatGPT, Gemini, Codex, Cursor and GitHub Copilot.

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-licence-dark.svg"><img src="assets/badge-licence-light.svg" alt="Licence: APACHE-2.0" height="30"></picture></a> <a href="CHANGELOG.md"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-version-dark.svg"><img src="assets/badge-version-light.svg" alt="Version: 0.5.0" height="30"></picture></a> <a href="https://www.npmjs.com/package/bhaweshtibrewal-crew"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-mcp-dark.svg"><img src="assets/badge-mcp-light.svg" alt="Mcp: ON NPM" height="30"></picture></a> <a href="https://bhaweshtibrewal.com/ai-agents/contracts-manager-agent/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-site-dark.svg"><img src="assets/badge-site-light.svg" alt="Website of the crew" height="30"></picture></a>

<h3><a href="#quick-install">Install</a> &nbsp;·&nbsp; <a href="https://github.com/bhaweshtibrewal/ai-agents">The whole AI crew</a></h3>

<p><picture><source media="(max-width: 600px)" srcset="assets/demo-phone.svg"><img src="assets/demo.svg" alt="From the worked example: a prospect asks for five times the liability cap, then the options with the risk of each." width="100%"></picture></p>

</div>

**Contracts Manager Agent** is a free, open-source AI agent skill. It keeps a dated contract register, extracts vendor terms, writes redline notes and frames custom asks as options. Drafts only, not legal advice. It works in any agent that loads the open Agent Skills format: Claude Code and the Claude apps, ChatGPT, Gemini, Codex, Cursor, GitHub Copilot and local agents (see [Use it with](#use-it-with)). An `AGENTS.md` copy covers other coding agents.

**"Please sign by Friday." What do you change?** Fifteen clauses come with a starting position for a small software seller, what is usual (with
the source), a fallback and the words to send. A small script reads their contract first:

```text
$ python3 scripts/clause_check.py scripts/sample/customer-contract.txt --ends 2027-03-31
  No limit (row 1 of the playbook), line 25
    "Supplier's liability for breach of sections 6, 7 and 8 is unlimited."
  Your product becomes theirs (row 9 of the playbook), line 15
    "All software, reports and changes made for Customer under this agreement are work made for hire and belong to Customer."
  NOT FOUND, look yourself: 1. Liability cap, 7. Price changes, 8. Service levels
LAST DAY TO CANCEL  30 Jan 2027 (60 days before 31 Mar 2027, line 9)
```

Shortened, from an invented contract. It reads .txt, .md and .docx on your own computer. It knows words and not meaning. It does not read
scans. Not legal advice: a lawyer reads the changes. Run it inside `skills/contracts-manager-agent/`.

## What it does

<h3>It knows where you stand</h3>

<img align="right" src="assets/row-1.svg" alt="It knows where you stand: quoted from the worked example" width="470">

Each clause is checked against your standard and your fallback. Anything outside both comes to you.

<br clear="all">

<h3>Vendor terms, read for what can hurt</h3>

<img align="right" src="assets/row-2.svg" alt="Vendor terms, read for what can hurt: quoted from the worked example" width="470">

It flags the gaps between what a vendor promises you and what you promise your customers.

<br clear="all">

<h3>The cancel date, not only the renewal</h3>

<img align="right" src="assets/row-3.svg" alt="The cancel date, not only the renewal: quoted from the worked example" width="470">

Each agreement gets its last day to cancel and a reminder 30 days before that.

<br clear="all">

<h3>Every decision is remembered</h3>

<img align="right" src="assets/row-4.svg" alt="Every decision is remembered: quoted from the worked example" width="470">

The next time someone asks for the same thing, the last answer is on file.

<br clear="all">

**What it won't do:** general legal questions (use the [Head of Legal Agent](https://github.com/bhaweshtibrewal/head-of-legal-agent)) or privacy deadlines (use the [Compliance Manager Agent](https://github.com/bhaweshtibrewal/compliance-manager-agent)).

<details>
<summary><b>Everything it does, in full</b></summary>

The Contracts Manager agent reads, marks up and tracks contracts. It never signs. Not legal advice.

1. **15 clauses with a position.** Say yes, can live with or stop, with the reason and what is usual.
2. **Words to send.** A short replacement for each clause, marked as a draft for your lawyer.
3. **A first reading by script.** Dangerous passages, clauses not found and the last day to cancel.
4. **Give and take.** Which three wishes to use first and what to ask for in return.
5. **NDAs, data terms and order forms.** Checklists, line by line.
6. **Vendor terms.** What they may do with your data and how fast they tell you about a breach.
7. **The register.** Every contract with its last day to cancel and a reminder.
8. **Options memo.** For what only the owner can decide, with the sum of money in each option.

The last word on each change belongs to the owner and a lawyer.

</details>

## Quick install

```bash
npx skills add bhaweshtibrewal/contracts-manager-agent
```

It works as a Claude skill and a Claude Code plugin. The routes for ChatGPT, Gemini, Codex, Cursor, GitHub Copilot
and local agents are under [Use it with](#use-it-with). Every install route is under [Install](#install).

## Use it over MCP

Load this agent, or the whole AI crew, into any MCP client (Claude Code, Claude Desktop, Cursor, Codex,
Gemini CLI and more) with the free local MCP server [bhaweshtibrewal-crew](https://github.com/bhaweshtibrewal/bhaweshtibrewal-crew).
It runs on your own machine and checks every file against the hub catalogue.

```bash
# this agent only
claude mcp add contracts-manager -- npx -y bhaweshtibrewal-crew --only contracts-manager-agent
# the whole crew
claude mcp add crew -- npx -y bhaweshtibrewal-crew
```

Setup lines for other clients are in the [MCP server README](https://github.com/bhaweshtibrewal/bhaweshtibrewal-crew#readme).

<details>
<summary><b>First run, how it works and the rules it follows</b></summary>

## First run

You get a first result from what you paste, before any question. Then the skill reads `.crew/profile.md` (shared by
every crew member) and `.crew/contracts-manager-agent.md` if they exist, asks at most 3 short questions with defaults
and offers to save the answers. They are whether they sell or buy, what the contract is worth in a year and which
country's law they know. Skip any question, or say "reconfigure" later. No secrets are stored, only environment variable
names.

## How it works

1. The skill is one folder: `skills/contracts-manager-agent/SKILL.md` plus 7 reference files that load only when a step needs them.
2. The agent loads it when a request matches the skill's description, or when it is asked for by name.
3. It follows the written workflow step by step and asks only for what is missing.
4. The skill is Markdown and one small Python script (standard library, no network): no binary, no background process and no account.

## Rules it follows

From `SKILL.md`, word for word:

- Quote their exact words with the line or section. Never sum up a clause you want to change.
- "Not found" means you looked and could not see it. It never means the contract is fine.
- Say what a clause costs in money or days, not that it is "risky".
- At most five changes in one mail. The order is in the playbook.
- What is usual has a source and a date, or is called a rule of thumb.
- A position changes only with the owner's yes. Write each answer down the same day.
- Never promise what they do not do today: hours, certificates, places of data.

</details>

<details>
<summary><b>When to use it and example prompts</b></summary>

## When to use it

The skill loads when a request looks like one of these:

- "Our biggest prospect is pushing to raise the liability cap. Which options do we have?"
- "Read this vendor's terms and data processing addendum before we sign up."
- "We are adding a new subprocessor. What notice do we owe customers?"
- "Build our contract register."
- "A prospect sent their NDA. Mark it up for review."

## Example prompts

```text
Our biggest prospect wants a 5x liability cap. Check the playbook and draft an options memo.

Review this customer's MSA and DPA against our positions playbook. List each issue with a suggested change.

Build our contract register with renewal and notice-to-cancel dates for every vendor.

We are adding a new subprocessor. What notice do we owe customers?
```

</details>

<details>
<summary><b>Use it with Claude, ChatGPT, Gemini, Codex, Cursor, GitHub Copilot and local agents</b></summary>

## Use it with

Contracts Manager Agent is one folder in the open Agent Skills format (`skills/contracts-manager-agent/SKILL.md`), so any agent that loads that format can use it as a skill. The routes below follow each tool's own docs. This repo's CI checks the format with the Agent Skills validator.

| Where | How to add it | Docs |
|---|---|---|
| Claude Code | Run `/plugin marketplace add bhaweshtibrewal/ai-agents` then `/plugin install contracts-manager-agent@bhaweshtibrewal` or copy `skills/contracts-manager-agent/` into `~/.claude/skills/` | [Skills](https://code.claude.com/docs/en/skills) |
| Claude apps (web, desktop, mobile) | Zip `skills/contracts-manager-agent/` and upload it as a skill, with code execution on | [Using skills](https://support.claude.com/en/articles/12512180-using-skills-in-claude) |
| Claude API | Upload the folder with the Skills API (`/v1/skills`) | [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) |
| ChatGPT (Business, Enterprise, Healthcare and Edu) | Skills, then Add, then Upload from your computer | [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) |
| ChatGPT (other plans) | Add `SKILL.md` to a Project (or as a skill where your plan has them) and ask it to follow the file | n/a |
| Gemini app (web, Mac, mobile; 18 or over) | Upload `SKILL.md`, the folder or a `.zip` of it on the Skills page | [Skills for Gemini Apps](https://support.google.com/gemini/answer/17094296) |
| Codex (CLI, IDE extension, app) | Copy the folder into `.agents/skills/` in the repo or `~/.agents/skills/` | [Codex skills](https://learn.chatgpt.com/docs/build-skills) |
| Antigravity and Gemini CLI | Copy the folder into `.agents/skills/` in the workspace or `~/.agents/skills/` | [Antigravity skills](https://antigravity.google/docs/skills), [Gemini CLI skills](https://geminicli.com/docs/cli/skills/) |
| Cursor (now Grok Build) | Copy the folder into `.agents/skills/` or `~/.cursor/skills/` | [Skills](https://docs.grok.com/build/agents-window/skills) |
| GitHub Copilot (VS Code, CLI, cloud agent, JetBrains) | Copy the folder into `.github/skills/`, `.agents/skills/` or `~/.copilot/skills/` | [About agent skills](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) |
| Windsurf (now Devin Desktop) | Copy the folder into `.agents/skills/` or `~/.agents/skills/` | [Skills](https://docs.devin.ai/desktop/cascade/skills) |
| OpenCode, goose and other local agents | Copy the folder into `.agents/skills/` or `~/.agents/skills/`; on a local model run `ollama launch opencode` | [OpenCode skills](https://opencode.ai/docs/skills/), [goose skills](https://goose-docs.ai/docs/guides/context-engineering/using-skills), [Ollama](https://docs.ollama.com/integrations) |
| Any other agent | Point it at `AGENTS.md`, or paste `SKILL.md` into its instructions | [AGENTS.md](https://agents.md) |

One copy into the shared `.agents/skills/` folder serves Codex, Antigravity, Gemini CLI, GitHub Copilot, Devin Desktop, OpenCode and goose:

```bash
git clone https://github.com/bhaweshtibrewal/contracts-manager-agent
mkdir -p ~/.agents/skills && cp -R contracts-manager-agent/skills/contracts-manager-agent ~/.agents/skills/
```

</details>

<details>
<summary><b>FAQ</b></summary>

## FAQ

### What is Contracts Manager Agent?

Contracts Manager Agent is a free, open-source AI agent skill published as part of Bhawesh Tibrewal's AI Crew. It keeps a dated contract register, extracts vendor terms, writes redline notes and frames custom asks as options. Drafts only, not legal advice.

### Is Contracts Manager Agent a Claude skill?

Yes. Contracts Manager Agent is a Claude skill in the open Agent Skills format: Claude Code, the Claude apps and the Claude API all load `SKILL.md` folders. It also installs as a Claude Code plugin from the crew marketplace.

### Does Contracts Manager Agent work with ChatGPT and Gemini?

Yes. ChatGPT Business, Enterprise, Healthcare and Edu workspaces can upload it as a skill. The Gemini app (web, Mac and mobile, signed in, 18 or over) takes a `SKILL.md`, folder or `.zip` upload. On other ChatGPT plans, add `SKILL.md` to a Project (or as a skill where your plan has them) and ask it to follow the file. Every route is under [Use it with](#use-it-with).

### Does Contracts Manager Agent work with Codex, Cursor, GitHub Copilot or Gemini CLI?

Yes. Each of them loads Agent Skills folders, per its own docs. Copy `skills/contracts-manager-agent/` into `.agents/skills/` in your project, or into `~/.agents/skills/` for every project. Cursor is now called Grok Build, and Gemini CLI is being replaced by Antigravity, which reads the same folder. Any other coding agent can follow `AGENTS.md`.

### Can Contracts Manager Agent run with a local model?

Yes, through a local agent that loads skills, such as OpenCode or goose. Copy the folder into `~/.agents/skills/`, then start the agent on a local model, for example with `ollama launch opencode`.

### How is Contracts Manager Agent installed?

Run `npx skills add bhaweshtibrewal/contracts-manager-agent`. The other routes are under [Install](#install): the Claude Code plugin marketplace, a manual copy or `AGENTS.md`.

### Is Contracts Manager Agent free?

Yes. It is licensed under Apache-2.0, so it can be used, changed and shared, in commercial work too.

</details>

<details>
<summary><b>Every install route</b></summary>

## Install

### 1. From the crew marketplace (all agents)

```text
/plugin marketplace add bhaweshtibrewal/ai-agents
/plugin install contracts-manager-agent@bhaweshtibrewal
```

### 2. From this repo alone

```text
/plugin marketplace add bhaweshtibrewal/contracts-manager-agent
/plugin install contracts-manager-agent@contracts-manager-agent
```

### 3. `npx skills add`

```bash
npx skills add bhaweshtibrewal/contracts-manager-agent
```

### 4. Manual copy

```bash
git clone https://github.com/bhaweshtibrewal/contracts-manager-agent
cp -R contracts-manager-agent/skills/contracts-manager-agent ~/.claude/skills/
```

For one project only, copy into `<project>/.claude/skills/` instead.

### 5. Codex, Gemini CLI, Cursor, Copilot and other agents

Copy `skills/contracts-manager-agent/` into `.agents/skills/` (one project) or `~/.agents/skills/` (all projects). The route for each
tool is under [Use it with](#use-it-with). An agent that does not load skills can follow `AGENTS.md`.

Installer commands change between versions. If one fails, check it against your tool's docs.

</details>

<details>
<summary><b>Repo layout and checks</b></summary>

## Repo layout

```text
skills/contracts-manager-agent/SKILL.md          the workflow (Agent Skills format)
skills/contracts-manager-agent/references/playbooks, templates and checklists
skills/contracts-manager-agent/scripts/   the script the skill runs, with sample data beside it
AGENTS.md                         the same workflow for other agents
tests/                            plain-assert tests (python3 tests/run_all.py)
tools/check_repo.py               lint: leaks, ids, contact details, house style
.claude-plugin/plugin.json        plugin manifest
.claude-plugin/marketplace.json   single-plugin marketplace
.github/workflows/check.yml       CI: lint, skill format check, gitleaks
CHANGELOG.md                      release notes
assets/                           header, demo and social preview images
llms.txt                          a short map of this repo for coding agents
CITATION.cff                      how to cite this repo
.github/repo-meta.json            GitHub description and topics
```

## Checking the repo

```bash
export CHECK_BANNED_WORDS=path/to/banned-words.txt   # your own private list, one word per line, never committed
python3 tools/check_repo.py --generic   # --generic: the video-study checks (post ids, view counts, captions) are off
python3 tests/run_all.py   # the tests: standard library only, no network
gitleaks detect --source .
pip install skills-ref && agentskills validate skills/contracts-manager-agent   # the skills-ref package installs agentskills
```

In CI the word list comes from the `CHECK_BANNED_WORDS` repo secret (the words themselves, one per line) and the
allow list from the `CHECK_ALLOW_PATTERNS` repo secret (one pattern per line).

</details>

## About the maker

Built by **Bhawesh Tibrewal**, an AI entrepreneur helping the world adapt to AI. His ventures:

- **[Xtarvrse](https://xtarvrse.com)**: starts and runs AI companies, one for each problem people face with AI.
- **[Quayutec](https://quayutec.com)**: one room where AI agents, tools and people work together.
- **[Xtarwall](https://xtarwall.com)**: agentic security for everything you ship.

Want help getting more from this skill, or a version tuned to your team? Connect with Bhawesh on
[LinkedIn](https://www.linkedin.com/in/bhaweshtibrewal), [GitHub](https://github.com/bhaweshtibrewal) or
[bhaweshtibrewal.com](https://bhaweshtibrewal.com).

## Licence

Apache License 2.0. See `LICENSE` and `NOTICE`. To cite this repo, use `CITATION.cff`.

Contracts Manager Agent, Copyright 2026 Bhawesh Tibrewal.

> **See every agent in Bhawesh Tibrewal's AI Crew:** [the crew hub](https://github.com/bhaweshtibrewal/ai-agents) · [the website with every agent](https://bhaweshtibrewal.com/ai-agents/)
