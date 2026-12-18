# Workflow rules 
- Work in pahses outlined in PLAN.md. Complete ONE phase, then stop and wait for approval before moving on to the next.
- A phase is complete when tests pass. Run `uv run pytest` and show results before asking for approval.
- After each phase, tick the checkbox in PLAN.md and add a 2-3 line note (what changed, what was tested, known gaps).

# Git rules
- Start each phase in a new branch from an up-to-date `main`.
- Never commit to or push to `main` directly.
- Commit as you go in small logical steps. Do not do one large commit per phase. One commit per concern (e.g. "add data loading", "add yaml policy rules").
- Commit messages should be one short summary line. Add body lines where the *why* is not obvious.
- Stage specific files, no `git add .`
- Do not `git push` without approval

# Code conventions
- Python: using the projects .venv (mangaged by uv, run everythign via `uv run`).
- Use descriptive variables, no names like `x_t`, `p`
- Use uv for package management. Dependencies live in `pyproject.toml` (dev tools in the `dev` dependency group) and locked in `uv.lock`. Install with `uv sync`, add with `uv add` (`uv add --dev` for dev tools). Never use plain `pip` or `uv pip`.

# Code quality
- Type hints on all function signatures.
- Before each commit, run `uv run ruff check --fix` and `uv run ruff format`. Commit only when both are clean.
