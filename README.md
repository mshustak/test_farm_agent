# tf-agent: TestFarm status agent for EPOSTESTS

`tf-agent` reads TestFarm (`http://testfarm-ncy.pdgm.com`) and reports the status of **EPOSTESTS-#** tests: their latest result, run history, when failures started, flakiness, the failing step, the error log and crash call stacks. It can also list every test in a group (`tests_group`, for example `Tomography_A`) with its latest status.

The project has two parts:
- **A command-line tool**, `tf-agent`. It is a Python 3.12 package managed with [uv](https://docs.astral.sh/uv/).
- **A Copilot custom agent**, `testfarm` ([.github/agents/testfarm.agent.md](.github/agents/testfarm.agent.md)). You ask it questions in Copilot Chat and it runs the tool and explains the results.

Only `EPOSTESTS-<number>` IDs are supported. Other prefixes, such as `SKUATESTS-...`, are rejected with exit code 2.

## Setup (one time)

```tcsh
# Install uv if it is not available: https://docs.astral.sh/uv/getting-started/installation/
git clone <repo-url> test_farm_agent
cd test_farm_agent
uv sync                              # creates .venv with the locked dependencies
uv run playwright install chromium   # browser used to keep the TestFarm login session
```

If Python 3.12 isn't found, run `uv python install 3.12`.

### Log in to TestFarm

The tool uses your own TestFarm login. The session is saved in `chrome_profile/` inside the project folder.

Remote machines usually have no display, so log in with credentials (tcsh):

```tcsh
setenv TF_USERNAME <your-username>
stty -echo ; echo -n "TestFarm password: " ; setenv TF_PASSWORD "$<" ; stty echo ; echo
uv run tf-agent login
unsetenv TF_PASSWORD
```

If you have a display, you can log in through a browser window instead with `uv run tf-agent login --headed`.

> **Never share or commit `chrome_profile/`.** It contains your logged-in session.

## Using the Copilot agent

1. Open this folder in VS Code.
2. In Copilot Chat, select the **testfarm** agent.
3. Ask questions such as:
   - "What's the status of EPOSTESTS-2421?"
   - "Show all failed tests in Tomography_A, trunk, latest run"
   - "When was EPOSTESTS-2201 last passing?"
   - "Why is the ES360_GPU_B group failing?"

[.vscode/settings.json](.vscode/settings.json) auto-approves commands that start with `uv run tf-agent`, so the agent runs them without asking each time. If you are still prompted, copy the `chat.tools.terminal.autoApprove` entry into your user settings.

## Command reference

```
uv run tf-agent <command> [options]
```

| Command | What it does |
|---|---|
| `login` | Logs in and saves the session to `chrome_profile/` |
| `status EPOSTESTS-<n>` | Overall verdict and flakiness, plus the latest run on each machine. For failing runs it adds the failing step, an error excerpt and the call stack |
| `history EPOSTESTS-<n>` | Run timeline (`--limit N`, `--failures-only`, `--platform TEXT`) |
| `onset EPOSTESTS-<n>` | Failure streaks, to tell whether the test is blinking or has regressed. `--classify N` labels the first N failures by type |
| `run <t_id>` / `run --task EPOSTESTS-<n>` | Details of one run: failure code, reason, step, error log, call stack |
| `group <GROUP>` | EPOSTESTS tests of a group with the latest result per platform |
| `overview` | All EPOSTESTS tests that ran in the selected branch/window, with latest vs previous status per site/platform |
| `powerbi` | Normalize TestFarm runs into local `runs.csv` and `status_changes.csv`, with SQLite state for repeated scheduled exports |

### `group` options

| Option | Meaning |
|---|---|
| `--status all\|passed\|failed` | Keep tests whose latest run passed or failed (`--failures-only` is the same as `--status failed`) |
| `--details` | For every failing run, add the code, reason, failing step, run link and error excerpt |
| `--error-lines N` | Number of error-log lines kept with `--details` (default 5, 0 = the whole log) |
| `--from` / `--to YYYY-MM-DD` | Date range (default: the last 7 days) |
| `--site NAME` | TestFarm site, can be repeated (default: `Israel` and `Pau`, where EPOS tests run) |
| `--platform TEXT` | Keep only platforms whose name contains TEXT, e.g. `linux` or `windows` |

### Common options

| Option | Default | Meaning |
|---|---|---|
| `--format text\|json\|md` | `text` | Output format |
| `--out PATH` | stdout | Write to a file, or to a directory (a file name is generated) |
| `--branch NAME` | `trunk` | Product branch |
| `--days N` | `90` | History window for `status` / `history` / `onset` / `overview` |
| `--refresh` | off | Ignore the response cache |
| `--cache-ttl SEC` | `21600` | How long responses are cached (0 = no cache) |
| `--request-delay SEC` | `0.5` | Minimum time between TestFarm requests |
| `--max-chars N` | `4000` | Shorten long logs in text output (0 = no limit) |

### Examples

```tcsh
uv run tf-agent status EPOSTESTS-2421
uv run tf-agent group Tomography_B --status failed --details --refresh
uv run tf-agent onset EPOSTESTS-2201 --days 180 --classify 5
uv run tf-agent group Workflow_C --format md --out output/
uv run tf-agent overview --branch V15.2 --days 30 --format md
uv run tf-agent powerbi --branch trunk --days 2 --out output/powerbi --refresh
uv run tf-agent powerbi --branch trunk --days 2 --dry-run
```

`powerbi` is intended to run from a daily or weekly scheduler. It fetches an overlapping window,
keeps idempotent state in `output/powerbi/state.sqlite`, and writes flat files for a later Blob/ADLS
publisher. It does not submit tests, change EPOS data, or invoke a Power BI Copilot/LLM.

`overview` labels pass/fail transitions as **Regressed**, **Recovered**, **Still failing**, or **Still passing**. Its previous-run comparison is per test, TestFarm site, and JIRA platform. It only includes tests that ran within the selected time window; a test with no previous run in that window is labeled accordingly. Use `--branch trunk`, `--branch V15.2`, or another product branch to select the environment.

## EPOS Reference Changes

`tf-reference` is a separate, guarded command for EPOS file operations. It shows a dry-run plan by default:

```tcsh
uv run tf-reference rename --survey Survey@giga-tlv --epos-user farmer --file-type trace --old-name "SOURCE_NAME" --new-name "TARGET_NAME"
uv run tf-reference maturity --survey Survey@giga-tlv --epos-user farmer --file-type trace --file-name "FILE_NAME" --maturity Gold
uv run tf-reference promote --survey Survey@giga-tlv --epos-user farmer --file-type tomo --line-id 1 --old-name "SOURCE_NAME" --new-name "TARGET_NAME"
```

Only after reviewing the printed commands and explicitly approving the plan, rerun it with `--apply --confirm "<exact phrase printed by the dry run>"`. VS Code also requires terminal approval for `tf-reference`; it is explicitly excluded from auto-approval. `promote` renames first and sets maturity to Gold only if RenameUtil reports the expected rename success. `PNS_HOST` is derived from the survey suffix and set only for the child process. The `reference-management` Copilot skill explains how to find the test/run-specific source and reference names. Never run the TestSuite replacement wrappers directly for a manual change.

## EPOS Reference Changes

`tf-reference` plans EPOS file rename/maturity operations without changing data by default. It supports `rename`, `maturity`, and `promote` (rename, then set maturity). `promote` stops before maturity if RenameUtil does not confirm the rename. Use only after verifying the candidate data and getting explicit approval:

```tcsh
uv run tf-reference promote --survey EagleFord_Anat@dell2-tlv --epos-user farmer \
   --file-type tomo --line-id 1 --old-name <candidate-name> --new-name <reference-name>
```

To apply, rerun with `--apply --confirm "<exact phrase printed by the dry run>"`. The terminal command has an explicit workspace auto-approval denial, so VS Code asks for approval too. PNS_HOST is derived from the survey suffix and set only for the child process. Do not execute TestSuite replacement wrappers directly; they may rename references and change maturity without the guarded confirmation flow.

### Failure codes

TestFarm reports a failure as `<letter><step>`. For example, `V3` means a check failed at step 3.

| Letter | Reason |
|---|---|
| `C` | Crash |
| `V` | Verify (a result check failed) |
| `R` | Run |
| `I` | Squish |
| `T` | Timeout |
| `O`, `X` | Other |

A flakiness score of 7/10 or lower means the test is flaky (10 = stable).

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | The task or run could not be found |
| `2` | Invalid arguments, for example a task ID that isn't EPOSTESTS |
| `3` | Not logged in to TestFarm: run `uv run tf-agent login` |

## Configuration

| Environment variable | Default | Purpose |
|---|---|---|
| `TF_BASE_URL` | `http://testfarm-ncy.pdgm.com` | TestFarm server |
| `TF_USERNAME` / `TF_PASSWORD` | none | Login credentials |
| `TF_PROFILE_DIR` | `chrome_profile` | Browser profile folder that holds the session |
| `TF_OUTPUT` | `output` | Output and cache folder (`output/.cache/tf_agent`) |

`--credentials-id ID` also reads the credentials from `<ID>_USR` / `<ID>_PSW`, which is how Jenkins provides credentials to a job.

## Use from any workspace (optional)

```tcsh
uv tool install /path/to/test_farm_agent    # puts a global `tf-agent` command on PATH
```

Then copy [.github/agents/testfarm.agent.md](.github/agents/testfarm.agent.md) to `~/.copilot/agents/` and change `uv run tf-agent` to `tf-agent` in it. Also add an auto-approve rule `"/^tf-agent( |$)/": true` to your user settings.

## Development

```tcsh
uv run pytest        # unit tests (no TestFarm access needed)
uv run ruff check    # lint
```

Project layout:

| Path | Contents |
|---|---|
| [src/tf_agent/cli.py](src/tf_agent/cli.py) | Command-line commands and options |
| [src/tf_agent/client.py](src/tf_agent/client.py) | Playwright login, request spacing, response cache, TestFarm URLs |
| [src/tf_agent/status.py](src/tf_agent/status.py) | Status, history, onset, run detail and group queries |
| [src/tf_agent/parsing.py](src/tf_agent/parsing.py) | Reads data out of TestFarm HTML and JSON (no network) |
| [src/tf_agent/report.py](src/tf_agent/report.py) | Text, JSON and Markdown output |
| [src/tf_agent/ids.py](src/tf_agent/ids.py) | EPOSTESTS ID checking |
| [reference/](reference/) | The original SKUATESTS scripts the tool was based on (not used at runtime) |

## Notes and limitations

- **Group lists only show tests that ran.** A test that didn't run in the date range doesn't appear. Widen `--from` if the list looks incomplete.
- **Build numbers aren't available.** EPOS run pages don't show a build line the tool can read, so `build` is usually `n/a`.
- **Logs only for failures.** Step logs are fetched only for failing runs. A very large log shows only "This log is too big to be displayed"; download it from the run page.
- **TestFarm page changes can break parsing.** Most data is read from the TestFarm web pages, so a change to those pages may need updates in `parsing.py`.
