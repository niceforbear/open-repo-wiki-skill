# open-repo-wiki-skill

[English](./README.md) · [中文](./README.zh-CN.md)

An open-source Agent Skill that generates **deep, structured wiki documentation** for any Git repository — project overview, catalog plan (spec), content pages with **line-number-level source citations**, and per-module knowledge cards. Everything is transparent, auditable, and runs in any agent environment that supports `SKILL.md`.

## Why this exists

Deep repository documentation — layered architecture views, module-level detail, line-number citations, state-machine diagrams — usually takes days of manual reading to write, and LLMs asked to "just document this repo" tend to produce shallow or hallucinated output. This skill turns *what makes repository documentation deep* into a reproducible, model-agnostic engineering pipeline:

- **Plan before writing** — a catalog plan acts as a spec and requires user confirmation before batch writing starts.
- **Zero-hallucination discipline** — every citation `file://path#Lx-Ly` must come from actually-read code; every symbol written into prose, tables, or diagrams must be verified to exist in the repository.
- **Domain invariants** — system-level constraints discovered during reconnaissance (dependency direction, state machines, layering) are recorded in `wiki_plan.yaml` notes and enforced across all pages.
- **Checkpoint-resumable** — `progress.json` tracks completed/pending pages; long runs can resume from interruption.

## Output layout

```
<repo>/.openrepowiki/
├── wiki_plan.yaml                 # planning config (notes + document whitelist)
├── progress.json                  # writing checkpoint
├── generation-report.md           # final report
└── <lang>/
    ├── meta/
    │   ├── overview.md            # project overview
    │   └── catalog-plan.json      # catalog plan (spec)
    ├── content/                   # wiki content pages (nested by catalog)
    └── knowledge/<lang>/<module>/ # knowledge cards
        ├── _module.yaml
        └── 5 cards: overview / architecture / tech stack / conventions / commands
```

## Installation

**Option A — npx installer (recommended)**

```bash
npx open-repo-wiki-skill
```

The installer auto-detects your agent's skills directory (e.g. `~/.qoder/skills`, `~/.claude/skills`, `~/.codex/skills`) and copies the skill there. Useful flags:

```bash
npx open-repo-wiki-skill --list           # show known skills locations
npx open-repo-wiki-skill --target <dir>   # install into a custom directory
npx open-repo-wiki-skill --uninstall      # remove the skill
```

**Option B — git clone**

```bash
git clone https://github.com/niceforbear/open-repo-wiki-skill.git <your-agent-skills-dir>/open-repo-wiki
```

Any agent runtime that honors `SKILL.md` can then pick it up. Requirements: Python 3.8+ (stdlib only) and `git`; `rg` (ripgrep) is recommended for the symbol checker.

## Usage

Tell your agent something like:

> Use the open-repo-wiki skill to generate a wiki for this repository.

The skill reads parameters from your message (target repo, language `zh`/`en`, output dir, scope filters, depth) and runs the pipeline:

| Phase | What happens |
| --- | --- |
| 0 Scan | `scan_scope.py` reports file count, language distribution, entry/build/doc files |
| 1 Reconnaissance | Reads README / AGENTS.md / build files / entrypoints; produces `overview.md` + system invariants |
| 2 Catalog plan | Produces `catalog-plan.json` + `wiki_plan.yaml`; **requires your confirmation** |
| 3 Content pages | Writes pages per template: cite header, TOC, components, diagrams (≥3), dependency analysis, performance notes, troubleshooting, conclusion, appendix of source paths |
| 4 Knowledge cards | `_module.yaml` + 5 cards per module; commands taken only from real repo files |
| 5 Verify & wrap up | Double verification (below), index page, generation report |

## Example

A complete session on any repository of yours:

```bash
# 1. Install once (on this machine or any other)
npx open-repo-wiki-skill
```

```text
# 2. Open your project with an agent that supports SKILL.md, and say:
> Use the open-repo-wiki skill to generate a wiki for this repository, in English.
```

The agent then walks through the pipeline interactively:

```text
Agent: Scanned 1,284 tracked files (Python 74% / Go 22%). Reconnaissance done —
       here is the proposed catalog (12 pages). Confirm to start writing?
You:   Confirmed.
Agent: Writing content pages... done. Verification: 236 citations, 0 broken;
       87 symbols, 0 hallucinated. Wiki is ready.
```

Result in your repo:

```text
<your-repo>/.openrepowiki/
├── en/content/project-overview.md        # plus one page per catalog entry
├── en/content/core-architecture.md
├── en/meta/catalog-plan.json
└── knowledge/en/<module>/...             # 5 knowledge cards per module
```

Browse the pages directly, or `git add .openrepowiki && git commit` to share the wiki with your team. To refresh pages after refactoring, ask the agent to rewrite the affected pages (local-rewrite mode).

## Tool scripts (stdlib only)

| Script | Purpose |
| --- | --- |
| `scan_scope.py` | Scope scan: file counts, language mix, suggested excludes |
| `verify_citations.py` | Validates every `#Lx-Ly` citation against the real repo (0 broken = done) |
| `verify_symbols.py` | Extracts identifiers from prose/tables/mermaid diagrams and checks they exist in the codebase — catches hallucinated class/method names, the hardest-to-spot failure mode of LLM-written docs |
| `compare_wikis.py` | Structural comparison between two wiki outputs (coverage, section coverage, citation density) |

## Writing contract highlights

- Every factual claim carries a line-number citation; ranges must come from actually-read code (never whole-file `L1-L<EOF>` ranges).
- Each second-level section ends with a **Sources** list; each diagram is followed by its source list.
- Minimum breadth per subsystem page: ≥6 referenced files — prevents systematically missing side subsystems.
- Symbols in diagrams are grep-verified before being written (never guessed from meaning).
- See [best-practices.md](./best-practices.md) for the full operating guide distilled from real runs.

## Limitations

- Writing quality depends on the executing agent model and its context budget.
- No automatic change detection: point out changed areas and use the skill's local-rewrite mode to refresh affected pages.
- No proprietary metadata files are required: `progress.json` + the generated index page provide navigation.

## License

MIT — see [LICENSE](./LICENSE).
