# Repository Guidelines

## Project Structure & Module Organization

`PLAN.md` specifies behavior and `DESIGN.md` records the approved proposal interface. Consult them before implementing metadata rules or provider behavior. Current code is in `core/`, with tests under `tests/`; see `README.md` for implemented scope.

The planned Python layout is:

- `main.py`: CLI entry point and multi-process queue aggregation.
- `config.py`: configuration, thresholds, and tag mappings.
- `providers/`: Apple Music, Beatport, Discogs, Deezer, and Bandcamp integrations.
- `core/`: clue parsing, normalization rules, artwork processing, and Mutagen tag writing.
- `ui/`: Tkinter review window, metadata diff, and artwork preview.
- `Tag_Selection.bat`: Windows launcher for foobar2000 integration.

The layout above includes future modules; check the filesystem before assuming a path is implemented. Keep small synthetic fixtures under `tests/` rather than committing music libraries or downloaded artwork.

## Build, Test, and Development Commands

Use Python 3.13 and the isolated `.venv`. Install development tools with `.\.venv\Scripts\python -m pip install -r requirements-dev.txt`.

After each Python code change, run `.\.venv\Scripts\python scripts/typecheck.py` and resolve diagnostics before moving to the next change. During TDD, a newly added test may deliberately fail until its implementation is added; finish each slice with the type checker and `.\.venv\Scripts\python -m unittest discover -s tests -v` passing. If a check cannot run, report the blocker explicitly rather than treating it as passed.

Use explicit annotations and control-flow checks to fix typing issues. Confine deliberate invalid-input casts to the relevant negative tests. Keep `pyrightconfig.json` shared with Pylance; preserve diagnostic coverage when fixing errors.

## Coding Style & Naming Conventions

Use four-space indentation for Python, `snake_case` for modules and functions, `PascalCase` for classes, and `UPPER_SNAKE_CASE` for constants. Keep provider access separate from normalization rules and file writes. Preserve exact tag names and release-type values defined in `PLAN.md`. No formatter or linter is configured.

## Testing Guidelines

Tests use standard-library `unittest`; no coverage threshold is established. Add focused tests for folder parsing, original-release dates, conditional album artists, vinyl numbering, and release classification. Name test modules `test_<feature>.py`. Mock provider responses and use temporary copies for tag-writing tests. Verify artwork is at least 1000 × 1000 pixels and strictly below 5,000,000 bytes.

## Commit & Pull Request Guidelines

This checkout has no Git metadata, so no existing commit convention can be inferred. Use concise imperative subjects, such as `Add Discogs vinyl track mapping`. Describe behavior changes, reference relevant plan sections or issues, and report validation performed. Include screenshots for UI changes.

## Configuration & Data Safety

Keep API credentials outside tracked files. Preserve the planned review-before-apply workflow, and validate writes using disposable audio fixtures before touching a personal library.

## Agent skills

### Issue tracker

Issues and specs are tracked as GitHub Issues in `mak017/foobar-tagger` using the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Uses the default five triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout (`GLOSSARY.md` and `docs/adr/` at the repo root, created lazily when needed). See `docs/agents/domain.md`.

## Workflow: which skill comes next

The team's path through the `mattpocock-skills`.
Pick the path per piece of work:

1. One decided behaviour? **Tiny:** grill (optional) → `/tdd` → `/clear` → `/code-review high` → `/pr`
2. Fits one context window? **One session:** `/grill-with-docs` → `/implement` → `/clear` → `/code-review high` → `/pr`
3. Path to done not visible? **Huge & foggy:** `/wayfinder` → the map's tickets → `/to-spec` → `/to-tickets` → build → `/clear` → `/code-review high` → `/pr`
4. About 5+ tickets in a real dependency graph? **Parallel:** `/grill-with-docs` → `/to-spec` → `/to-tickets` → `/implement-spec` → `/clear` → `/code-review high` → `/pr`.
   Otherwise **Main flow:** the same, with `/implement #N` per ticket instead of `/implement-spec`.

- **Always name the next step.** When a step finishes, end the reply with the
  next step on the chosen path and the exact command to type. `/to-spec`,
  `/to-tickets`, `/implement` and `/implement-spec` start only when the user
  types them, so suggest them; never stand in for them.
- **A finished wayfinder map hands off to `/to-spec`** (then `/to-tickets`), not
  to a hand-written plan. Specs and tickets live on GitHub Issues;
  `docs/superpowers/` is gitignored and holds local drafts only.
- **Jira holds the deliverable** (the story QA tests), and every GitHub issue and
  PR references its key. Slices stay GitHub sub-issues; Jira sub-tasks only when
  the user asks (Routing rule, `docs/agents/issue-tracker.md`).
- **Cite, don't restate:** specs and tickets cite the decision, spec section or
  `file:line` they rest on.
