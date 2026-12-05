# repo-hygiene-reorg

Skill and audit script to clean Git repositories end-to-end before publishing, opening to collaborators, or consolidating a codebase.

## What This Skill Solves

Over fast development cycles with local agents and tools, repositories often accumulate artifacts that do not belong in the product:

- Configuration files, prompts, skills, and reports from agents or linters (`.agents/`, `.claude/`, `.codex/`, `.cursor/`, `AGENTS.md`, `CLAUDE.md`, inline lint comments, etc.).
- Legacy code with no real importers, discarded prototypes, and local SQLite databases committed by mistake.
- Heavy directories of screenshots, videos, ZIPs, and duplicate visual catalogs.
- Documents from previous rounds or evaluation inputs that need to be removed, organized into `docs/`, or extracted into a separate repository.
- Real names in test fixtures, server IPs, internal hostnames, and old credentials still accessible in Git history.

## The 3 Triage Destinations

| Destination | When to use | Effect |
|---|---|---|
| **Delete permanently** | AI leftovers, dead code, duplicate media, local databases, old secrets | Removed from the working tree and purged from all commits with `git-filter-repo` |
| **Reorganize into `docs/`** | Technical, operational, or evaluation docs useful to the team | Moved/standardized under `docs/`, scrubbed of private traces, and referenced in `README.md` |
| **Extract to `<repo>-docs`** | Large manuals, meeting notes, audio files, and historical reports that should leave the code repository | Filtered into a separate private repository with readback verification before purging from the main repo |

## Requirements

- `git`
- `python3` (no external dependencies required for the auditor)
- [`git-filter-repo`](https://github.com/newren/git-filter-repo) (for history rewriting)
- [`gh` CLI](https://cli.github.com/) (optional, to create `<repo>-docs`, clean branches/description, and verify readback on GitHub)

## Installation

Clone into your agent skills directory (or into `~/.agents/skills/` and create symlinks for each CLI):

```bash
git clone <this-repo-url> ~/.agents/skills/repo-hygiene-reorg
chmod +x ~/.agents/skills/repo-hygiene-reorg/scripts/audit-repo-hygiene.py
```

To expose it across multiple clients (examples):

```bash
ln -sfn ~/.agents/skills/repo-hygiene-reorg ~/.claude/skills/repo-hygiene-reorg
ln -sfn ~/.agents/skills/repo-hygiene-reorg ~/.codex/skills/repo-hygiene-reorg
ln -sfn ~/.agents/skills/repo-hygiene-reorg ~/.gemini/config/skills/repo-hygiene-reorg
```

## Usage

### With an Agent

Ask directly in chat referencing the skill:

- *"Use the `repo-hygiene-reorg` skill to clean AI leftovers and dead code from this repo."*
- *"Run `repo-hygiene-reorg`, move the evaluation docs to `<repo>-docs`, and scrub history before force-pushing."*

### Standalone Audit Script

Read-only inventory of the current working tree (categories, sizes in MB, worktrees, AI traces, IPs/local paths, and emails):

```bash
python3 scripts/audit-repo-hygiene.py --repo /path/to/repo --inventory
```

Full history audit (paths, commit messages, authors, and all non-binary blobs):

```bash
python3 scripts/audit-repo-hygiene.py \
  --repo /path/to/repo \
  --audit-history \
  --ref main \
  --extra-regex "private-domain\.local|10\.0\.0\.|Real Name"
```

The `--audit-history` mode exits with code `0` only when `PATH_HITS=0`, `MSG_HITS=0`, and `BLOB_HITS=0`.

## Workflow Guardrails

1. **Mandatory backup:** creates and verifies a `git bundle --all` before any change.
2. **Worktree protection:** never runs `git-filter-repo` in the main directory when worktrees are attached or uncommitted changes exist.
3. **Pre-force-push review gate:** allows validating everything via a temporary branch (`preview/clean-repo`) and local preview before overwriting the main branch.
4. **Preserve real features:** separates developer tools used by the agent from legitimate application integrations (such as the product's own AI API calls).
