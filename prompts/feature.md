---
name: feature
description: Recommend a small paper-handler improvement, then implement the best verifiable candidate
agent: build
---
## Task

Recommend improvements for paper-handler, then implement the single best small,
safe, and verifiable candidate.

- Scope: {{default "the whole project" .scope}}
- Mode: {{default "plan" .mode}}

In `plan` mode, make no edits: return the ranked recommendations and the
selected candidate with a plan. In `apply` mode, implement only the selected
candidate and keep the change as small as the feature allows.

## Survey

Establish the facts from `README.md`, `AGENTS.md`, `pyproject.toml`, `flake.nix`,
`nix/checks.nix`, `justfile`, the built-in templates, and the test suite:

1. How do the CLI, MCP server, templates, and Nix modules fit together now?
2. What gaps would a paper author or agent notice (template defaults, lint
   coverage, MCP tools, error hints, rendering diagnostics, docs)?
3. Do not propose features that need a new network service, paid API, or an
   unapproved dependency or product decision.

## Recommend

Return three to five ranked candidates under `## Recommendations`. For each:

- one sentence of user value;
- the smallest implementation surface;
- how the offline test suite or `nix flake check` proves it;
- the risk, or why to defer.

Pick exactly one under `## Selected`:

- it must be implementable with the existing Python/Nix toolchain;
- it must be bounded: one CLI/MCP behaviour fix, one template refinement, one
  checker, or one documentation/metadata fix;
- it must preserve the template rendering contract and offline corpus design.

## Implement

In `apply` mode:

- Implement only the selected candidate.
- Keep documentation, templates, and tests aligned when behaviour changes.
- Update `uv.lock` only if a dependency changes; do not add one without need.
- Run `nix develop .#bootstrap -c uv run ruff check .` and
  `nix develop .#bootstrap -c uv run pytest -q`, plus `nix flake check` when
  the change touches Nix outputs, modules, or rendering.

## Constraints

- Do not change behaviour unrelated to the selected candidate.
- Do not invent CLI flags, MCP tools, flake outputs, or dates.
- Do not edit `.github/`, `.opencode-ci.json`, or `prompts/`.
- Do not add dependencies unless the candidate requires one, and justify it.
- Stop and report if the candidate needs a product decision.

## Output

Return, in this order:

1. `## Recommendations` — ranked candidates with value, surface, proof, risk.
2. `## Selected` — the chosen candidate and why.
3. `## Changes` — files changed and why, or `none` in `plan` mode.
4. `## Verification` — each command run and its result.
5. `## Follow-ups` — deferred candidates and open questions.
