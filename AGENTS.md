# AGENTS.md — paper-handler

Guidance for agents working in this repository. Read this before editing.

## What this project is

Academic paper infrastructure for Quarto + Typst (LaTeX optional): a Python CLI,
an MCP server for agents, and NixOS/Home Manager/opencode modules. The same
corpus renders offline via a pinned Nix toolchain on a laptop or server.

## Commands

```bash
nix develop .#bootstrap -c uv run pytest -q     # offline test suite
nix develop .#bootstrap -c uv run ruff check .  # lint
nix flake check                                 # pytest + module evals + MCP + render
nix develop                                     # editable venv + full render toolchain
nix develop .#bootstrap -c uv lock             # refresh uv.lock after dependency edits
just test / just lint / just render-example / just check
```

`nix develop .#bootstrap` is Python + uv only and evaluates before the first
`uv.lock`. Use the default shell for anything that renders.

## Invariants

1. **Dependency source of truth is `pyproject.toml` + `uv.lock`.** Do not add a
   dependency list to `flake.nix`; the package is built with uv2nix.
2. **Templates ship inside the package.** Built-ins live in
   `src/paper_handler/templates/` (`typst-article`, `latex-article`,
   `research-article`, `literature-review`, `coursework-report`); `paper-handler new` must work
   offline on a fresh checkout. Corpus templates override same-named built-ins.
3. **Configuration precedence is layered and local.** `/etc` < XDG < corpus
   `paper-handler.toml` < `--config`/`PAPER_HANDLER_CONFIG` < environment
   overrides. Keep relative paths resolved against the file they came from.
4. **MCP server stays stdlib-only.** It runs in the same derivation as the CLI;
   tools live under `src/paper_handler/mcp/tools/`, shared logic belongs in
   `paper_handler.documents` (implemented in `document_core.py` and
   `document_lint.py`).
5. **Tests are sandboxed.** `tests/conftest.py` strips ambient `/etc` and
   `PAPER_HANDLER_*`; do not rely on host Quarto or network in the offline
   suite. Render checks belong in `nix flake check`.
6. **Keep facts grounded.** Do not invent commands, flags, model/tool names, or
   flake outputs; verify against the source and `nix flake check`.
7. **Protected automation.** `.github/`, `.opencode-ci.json`, and `prompts/`
   are restored by opencode-ci before it commits; edit them only deliberately
   and never weaken checks.

## Automation

`.github/workflows/opencode-ci.yml` is the event and manual-dispatch caller for
the shared opencode-ci defaults workflow: issue triage/fix, PR review/fix, and
the push gate. `.github/workflows/opencode-scheduled.yml` owns the explicit
daily schedule (`schedule-group: day`, `mode: apply`) for the `feature`
implementer (`enable-implement: true`, local `prompts/feature.md`),
every-other-day harden/verify, and weekly docs drift.
`.github/workflows/opencode-failure-review.yml` reacts to failed watched
workflows, runs a daily safety-net sweep, and supports manual dispatch; the
shared failures workflow deduplicates `ci-failure` issues, runs `ci-review`,
publishes upstream findings, and dispatches bounded issue-fix repairs.
Repo-connect receivers (`upstream-receive.yml`, `release-digest.yml`) apply
upstream issue changes and release digests locally; the upstream poll remains a
manual fallback.

Custom gated workflows using `opencode-ci`:

- `paper-audit.yml` — monthly (or manual) read-only audit of docs, templates,
  and the example corpus; findings go to a `paper-audit` issue.
- `template-review.yml` — read-only Quarto/Typst/LaTeX template review on a
  same-repository non-draft PR labelled `template-review`, or manually; findings
  comment on the PR.
- `upstream-setup.yml` — one-click label creation and upstream doctor.

CI (`ci.yml`) runs ruff, pytest, actionlint, and `nix flake check`; `ci` is the
required status check on `master`.
