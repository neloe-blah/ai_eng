# AI usage summary: 

Built with Claude Code (Claude Opus 5.5) using a spec → plan → phase-by-phase workflow,
with my review and approval after each phase.

## Totals
| Metric                        | Value                                                    |
| ----------------------------- | -------------------------------------------------------- |
| Total model cost              | ~$5.70                                                   |
| Time in Claude Code sessions  | ~2h 02m (budget: ~3h)                                    |
| Build end-to-end (from git)   | ~2h 25m: planning start → final PR merged                |
| Model generation time         | ~12 min                                                  |
| Prompt cache hit rate         | 92–96% of input tokens per session                       |
| Commits                       | 34 (one per concern), one PR per phase                   |
| Production code / tests       | 695 / 393 lines                                          |
| Tests                         | 32, all passing in ~1s; ruff clean                       |

## By session
| Session                        | Cost  | Elapsed |
| ------------------------------ | ----- | ------- |
| Planning                       | $0.56 | 29m     |
| Phase 1: setup + mock data     | $0.62 | 10m     |
| Phase 2: policy engine         | $0.80 | 10m     |
| Phase 3: audit log + approvals | $0.46 | 5m      |
| Phase 4: gateway pipeline      | $0.83 | 14m     |
| Phase 5: staff CLI             | $0.68 | 15m     |
| Phase 6: MCP server            | $1.11 | 13m     |
| Final acceptance               | $0.64 | 26m     |
