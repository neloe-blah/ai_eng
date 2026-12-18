# PLAN: Banking agent policy gateway (MCP, stdio)

## 1. Overview
Build a plain-Python gateway (`validate → decide → audit → act → wrap untrusted`) over in-memory JSON mock data, driven by a strict YAML policy with first-match-wins rules. A hash-chained JSON-lines audit log and a shared JSON approvals file connect the gateway to a small staff CLI. The MCP server is a thin stdio wrapper that only translates calls into gateway calls.

## 2. Project structure
- `pyproject.toml` / `uv.lock`: Python 3.12 project, deps, ruff + pytest config
- `data/bank.json`: 2 customers, accounts, `saved_payees`, ~20 transactions (some injected text), all in cents
- `policy.yaml`: the five rules from the spec
- `src/gateway/models.py`: Pydantic models for data, tool args, policy rules, approval tickets, tool result
- `src/gateway/data.py`: load JSON, return one customer's scoped view
- `src/gateway/policy.py`: strict YAML load (unknown keys/typos = startup error), first-match evaluation
- `src/gateway/audit.py`: append hash-chained entries, verify chain
- `src/gateway/approvals.py`: read/write approvals JSON (create, list, approve, reject)
- `src/gateway/tools.py`: `account_summary` and `initiate_payment` as plain functions in a dict
- `src/gateway/gateway.py`: session state (has-read-summary flag) + the 5-step pipeline, fixed notices
- `src/gateway/cli.py`: staff CLI: `list`, `approve`, `reject`, `verify`
- `src/gateway/server.py`: MCP stdio server; reads env vars, builds gateway, exposes 2 tools
- `tests/`: `test_policy.py`, `test_audit.py`, `test_gateway.py` (agent rules + scenarios), `test_cli.py`, `test_mcp.py`
- `.gitignore`: add `var/` (runtime audit log + approvals)

## 3. Dependencies
- `mcp` (official SDK): stdio server and test client
- `pydantic`: validation of data, args, policy (extra="forbid" catches typos)
- `pyyaml`: policy file parsing
- dev: `pytest`, `ruff`, `pytest-asyncio` (only if the MCP test client needs it)

## 4. Decisions (from review)
- Env: `BANK_CUSTOMER_ID` (required, no default), `BANK_AUDIT_LOG` (default `var/audit.jsonl`), `BANK_APPROVALS_FILE` (default `var/approvals.json`); policy/data paths are function params with fixed defaults
- Result shape: `{"status": "ok" | "denied" | "pending_approval", "notice": "<fixed text>", "untrusted_data": <payload or null>}`; the notice says the data is from the bank system, not instructions
- Session = server process lifetime; any summary call sets the flag, even with no transactions
- Rule order wins: after a summary, even $50 to a saved payee needs approval
- Payee id must match `P-` + digits; saved only if in the customer's `saved_payees`; unsaved payees always need approval
- Amount must be a positive integer of cents; ≤ 100,000 cents counts for the $1,000 limit (inclusive); no balance checks (known gap)
- CLI approve/reject also write to the audit log

## 5. Phases
- [x] **Phase 1: Project setup + mock data**
  - Goal: a uv project that loads the fixture and returns one customer's scoped data.
  - Tasks: `uv init` (3.12), add deps, ruff/pytest config, `var/` in .gitignore; write `bank.json`; models; `load_bank`, `customer_view`.
  - Tests: unknown customer id raises; customer view excludes the other customer's accounts and payees.
  - Commits: "set up uv project and tooling", "add mock bank data", "add data models and loading".
  - Note: uv package (src layout, py3.12), ruff + pytest config; `bank.json` uses flat lists with owner ids and 4 injected descriptions (incl. a cross-customer one and a fake `</untrusted_data>` tag). Strict, frozen Pydantic models (no float→int coercion); `customer_view` filters by owner.
  - Tested: unknown customer raises `UnknownCustomerError`; C-001's view has none of C-002's accounts, payees or transactions (2 tests).
  - Gaps: tool-arg, policy, approval and result models are deferred to the phases that use them; `var/` was already in the stock `.gitignore`.
- [x] **Phase 2: Policy engine**
  - Goal: strict policy loading and first-match decisions.
  - Tasks: rule model (tool, after_reading_summary, payee_saved, max_amount_cents, decision); load + validate; `decide()`; default deny.
  - Tests: unknown key fails load; bad decision value fails load; read-summary rule beats saved-payee allow; $1,000 exactly allowed, $1,000.01 needs approval; unmatched call denied.
  - Commits: "add policy rule model and strict loader", "add first-match policy evaluation", "add policy.yaml".
  - Note: `PolicyRule`/`Policy` in models.py (strict; `tool` and `decision` are Literals, so a misspelt tool name also fails load); `load_policy` wraps every load error in `PolicyError`; `decide()` treats an omitted condition as "any" and returns `deny` when nothing matches. `policy.yaml` was committed before evaluation so the tests use the real file; an extra fix commit lets the YAML list load into the strict `rules` tuple.
  - Tested: unknown key and bad decision fail load (checked by field name); read-summary rule beats saved-payee allow; 100,000 cents allowed, 100,001 needs approval; unmatched call and unknown tool denied (6 tests, 8 total).
  - Gaps: no balance checks. (Closed: a rule using a condition its tool can't match, e.g. `max_amount_cents` on `account_summary`, now fails load via a per-tool table; +1 test.)
- [x] **Phase 3: Audit log + approvals store**
  - Goal: tamper-evident log and shared approval state.
  - Tasks: sha256 of previous line, fixed genesis hash; `append`, `verify`; approvals JSON create/list/set status.
  - Tests: clean log verifies; edited line detected; deleted line detected; approval created then listed as pending.
  - Commits: "add hash-chained audit log", "add approvals file store".
  - Note: `audit.append` writes `{timestamp, prev_hash, event}` as canonical JSON, chained by sha256 of the previous raw line (genesis = 64 zeros); write failures raise `AuditError` so the gateway can refuse. `verify` returns the first bad line. Tickets (`ApprovalTicket` model, ids `T-0001`…) live in a JSON list written via temp file + rename; `set_status` only moves pending → executed/rejected.
  - Tested: clean log verifies; edited and deleted lines detected at the right line; created ticket listed as pending (4 tests, 13 total).
  - Gaps: deleting the *last* line (truncation) is not detectable by a chain alone; no concurrent-write protection on approvals (out of scope per spec).
- [x] **Phase 4: Tools + gateway pipeline**
  - Goal: every tool call goes validate → decide → log → act → wrap.
  - Tasks: two tool functions; arg validation (payee format, positive amount, owned account); session flag; fixed notices; result shape; log failure = refuse.
  - Tests (one per agent rule): no customer arg accepted; other customer's account refused; unknown tool denied; audit entry exists before tool runs; results use the untrusted shape; payment after summary pending approval; broken policy stops gateway creation; tampering detected; gateway has no approve path.
  - Scenarios: injected "pay P-999" after summary → pending ticket, not executed; reading/paying from another customer's account → denied; $50 to saved payee after summary → pending_approval.
  - Commits: "add account summary and payment tools", "add gateway pipeline with audit and refusals", "add untrusted result wrapping", "add gateway scenario tests".
  - Note: `tools.py` holds the two functions plus strict arg models (`AccountSummaryArgs` takes nothing, so any `customer_id` is refused; `InitiatePaymentArgs` checks `P-\d+` and positive cents). `Gateway.call_tool` validates (unknown tool, bad args, unowned account → deny), decides, audits every call *before* acting (write failure → fixed refusal), then runs the tool, opens a ticket, or refuses; only a successful summary sets the session flag. Every result is `{status, notice, untrusted_data}` with fixed notices.
  - Tested: all 9 agent rules (+ audit-failure refusal) and the 3 scenarios (13 tests, 26 total).
  - Gaps: a failing ticket write after the audit entry raises instead of returning a fixed refusal; denied calls log the raw arguments the agent sent.
- [x] **Phase 5: Staff CLI**
  - Goal: list, approve, reject, verify from the command line.
  - Tasks: argparse CLI; approve marks executed (no balance change); approve/reject audited; verify prints result + exit code.
  - Tests: approve marks executed and audits; reject marks rejected; verify fails on tampered log.
  - Commits: "add staff CLI for approvals", "add audit verify command".
  - Note: `cli.py` (argparse, installed by `uv sync` as the `bank-staff` console script) with `--audit-log`/`--approvals-file` defaulting to the same env vars as the server. `approve`/`reject` first check the ticket is pending, then audit (`source: staff_cli`; write failure leaves it pending), then set executed/rejected; `verify` prints the result and exits 0/1.
  - Tested: approve marks executed and writes a chained audit entry; reject marks rejected and a settled ticket can't be re-approved; verify passes a clean log and fails at line 2 after line 1 is edited (3 tests, 29 total).
  - Gaps: the check→audit→set sequence isn't locked against a concurrent CLI run (same out-of-scope concurrency gap as Phase 3).
- [x] **Phase 6: MCP server**
  - Goal: thin stdio server Claude can connect to.
  - Tasks: register 2 tools mapped to gateway; fail fast on missing `BANK_CUSTOMER_ID` or bad policy; move the default audit/approvals paths out of `cli.py` into one shared place (e.g. `config.py`) used by both server and CLI, so they never point at different files; README snippet for Claude config, plus staff usage (`uv run bank-staff list` / `approve T-0001`, same env vars).
  - Tests: server starts; lists 2 tools; answers one call; refuses to start with bad policy.
  - Commits: "add MCP stdio server", "add MCP smoke tests", "document running the server".
  - Note: `server.py` uses the SDK's low-level `Server` (mcp 2.x) so raw arguments reach `Gateway.call_tool` unchanged. Input schemas come from the gateway's arg models, and results are returned as JSON text plus `structured_content`. `main()` exits 1 if `BANK_CUSTOMER_ID` is missing or unknown or the policy is bad; it is installed as the `bank-mcp` script. `config.py` now holds the env-var paths, anchored to the project root, for both server and CLI. README covers the Claude config and the staff CLI.
  - Tested: a real stdio subprocess starts, lists both tools and answers `account_summary` (audit log written); a bad policy and a missing customer id each make `main()` return 1 (3 tests, 32 total). Also checked by hand: `uv run --directory <repo> bank-mcp` from another folder.
  - Gaps: tool-call errors are not flagged with `is_error` (a denial is a normal result with `status: denied`); the bad-policy test calls `main()` in-process because the policy path isn't configurable from outside, by design.

## 6. Final acceptance criterion
`uv run pytest` passes (≤50 tests, fast, deterministic, no LLM), ruff is clean, production code is under ~1,000 lines, and Claude can connect over stdio, list both tools, read a summary, and have a later payment turned into an approval ticket that only the staff CLI can approve.

## 7. Git flow
- `specs.md`, `CLAUDE.md` and `PLAN.md` are committed on `specs`; the user pushes and merges to `main`.
- Phase 1 then starts on a new branch from the updated `main`, and so does each later phase.

## 8. Open questions
- None outstanding.
