# VS Code and TestFarm Agent Workspace Onboarding

This guide sets up VS Code for working with the TestFarm agent and EPOS TestSuite files in a Perforce workspace. Perform the setup and exercises on your personal Linux machine through VS Code Remote-SSH. Commands assume a `tcsh` terminal; adapt them if your default shell differs.

[Open the onboarding presentation](TestFarm%20Workspace%20Onboarding.html).

## Learning Objectives

By the end of the session, you should be able to:

- Connect to your Linux machine with VS Code Remote-SSH and organize related folders in a workspace.
- Set up the TestFarm agent and Perforce extension, and recognize where MCP servers are configured.
- Use Copilot to investigate a TestFarm group and query Azure DevOps through MCP.
- Review Copilot's changes and commands, and create a VS Code task and shortcut for a small tool.

## 90-Minute Agenda

| Time | Activity |
|---|---|
| 10 min | Remote-SSH, workspace folders, and VS Code navigation |
| 15 min | Clone and set up the TestFarm agent and Perforce |
| 20 min | TestFarm group report and failure investigation |
| 15 min | Connect to Azure DevOps MCP and query issues |
| 20 min | Build and run the memory checker with Copilot |
| 10 min | Review, questions, and troubleshooting |

Complete the access checks below before the session. If setup takes longer than planned, treat the memory-checker exercise as a stretch goal and use the time for troubleshooting.

## Onboarding Outline

1. [Check prerequisites](#1-prerequisites).
2. [Clone or update the TestFarm agent repository](#2-get-or-update-the-testfarm-agent).
3. [Open the project in VS Code and install extensions](#3-open-the-project-in-vs-code).
4. [Set up `uv` and Python dependencies](#4-set-up-python-dependencies).
5. [Add the TestSuite folder to the workspace](#5-add-testsuite-files-to-your-workspace).
6. [Verify and configure Perforce](#6-configure-the-perforce-extension).
7. [Use the Azure DevOps MCP servers](#7-use-the-azure-devops-mcp-servers).
8. [Complete the exercises](#8-exercises):
	1. [8.1 TestFarm agent exercise](#81-testfarm-agent-exercise).
	2. [8.2 GitHub Copilot MCP exercise](#82-github-copilot-mcp-exercise).
	3. [8.3 VS Code exercise](#83-vs-code-exercise).

Optional: [Log in to TestFarm](#optional-log-in-to-testfarm) and [run local checks](#optional-run-local-checks).
See also [Copilot basics](#copilot-basics), [troubleshooting](#troubleshooting), and [backup examples](#backup-examples).

## 1. Prerequisites

- Access to the TestFarm agent Git repository.
- Git command-line client installed and available in the terminal (`git --version`). If it is missing, install Git using your organization's approved method.
- <span style="color: #0078d4;">SSH access to your personal Linux machine, and VS Code with the Remote - SSH extension and access to the extensions required by your organization. Connect to your machine using <strong>Remote-SSH: Connect to Host</strong> before starting.</span>
- Python 3.12 or newer and `uv` for running the agent.
- Access to the EPOS Perforce server and a configured Perforce workspace/client.

### Pre-Training Checklist

- [ ] Confirm you can connect to your personal Linux machine using VS Code Remote-SSH.
- [ ] Confirm access to the TestFarm agent Git repository and obtain its clone URL.
- [ ] Confirm your Perforce client is configured and the TestSuite checkout is synced.
- [ ] Confirm your GitHub Copilot account is enabled and you can open Copilot Chat.
- [ ] Confirm you can sign in to TestFarm and the relevant Azure DevOps organization with your own accounts.
- [ ] Identify an authorized machine-list file and SSH access to its nodes for the memory-checker exercise.

## 2. Get or update the TestFarm agent

If you do not have a local clone, choose where you want the repository stored. Create the parent directory first if it does not exist, then pass the full destination path as the final argument to `git clone`. For example:

```tcsh
mkdir -p <your path>
git clone https://github.com/mshustak/test_farm_agent <your path>/test_farm_agent
cd <your path>/test_farm_agent
```

Replace `<your path>` with the desired parent directory. The destination itself must not already contain files.

If you already have a clone, open its folder in a terminal and check for local changes before updating:

```tcsh
git status --short --branch
git pull --ff-only
```

`--ff-only` prevents Git from creating an unexpected merge commit. If the working tree has changes, review or preserve them before pulling; do not discard them as part of setup.

Git does not need an author identity to clone or pull, but it does need one to create commits. Before your first commit, configure your name and email if Git asks you to:

```tcsh
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

Replace the example values with your name and an email associated with your GitHub account. For privacy, you can use the GitHub-provided `noreply` address. These `--global` settings apply to all repositories for your account; omit `--global` to configure the identity only for this clone.

## 3. Open the project in VS Code

Open the cloned repository root (for example, `<your path>/test_farm_agent`) with **File > Open Folder**. Open the repository root, not just `src/` or `tests/`, so VS Code can discover the Python project, Copilot agent, skills, settings, and tests together. If you already have a multi-root workspace open, choose **File > Add Folder to Workspace** and select that same repository path instead.

Install the required Perforce extension in VS Code:

1. Open the Extensions view and search for `Perforce for VS Code`.
2. Select the extension published by `mjcrouch` (the listing describes it as a 2020 fork), then install it.
3. Install or enable the extension on your personal Linux machine over SSH. Confirm VS Code says the extension is enabled on the SSH host.

![Perforce for VS Code extension listing shown in the VS Code Extensions view](perforce-vscode-extension.svg)

**Perforce also has a relatively new official VS Code extension, published by Perforce Software. You can try it as an alternative if you prefer; check your organization's extension policy before installing it.**

Install GitHub Copilot/Chat, Python, and Pylance too if they are part of your team's setup. Follow your organization's extension policy.

## 4. Set up Python dependencies

First check whether `uv` is available:

```tcsh
uv --version
```

If the command is not found, install `uv` using your organization's approved method. On Linux, the official installer is:

```tcsh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

After installation, add this alias to `~/.cshrc`:

```tcsh
alias uv "~/.local/bin/uv"
```

Open a new terminal and confirm `uv --version` works. Once `uv` is available, run these from the repository root:

```tcsh
uv sync
uv run playwright install chromium
```

In VS Code, select the project environment (`.venv`) as the Python interpreter if it is not selected automatically.

## 5. Add TestSuite and optional directories to your workspace

The TestFarm agent repository is managed by Git. Add the local Perforce TestSuite folder as a separate workspace folder, and add any other directories you need if useful:

1. Make sure your Perforce workspace/client is configured and synced by your team's normal process.
2. In VS Code, choose **File > Add Folder to Workspace** and select:

	```text
	/users/<your user>/trunk/project/TestSuits
	```

	Replace `<your user>` with your Linux username.
3. Give the folder a recognizable name, such as `TestSuite`, if VS Code offers a workspace-folder rename.
4. To save the multi-root workspace, choose **File > Save Workspace As** and store the `.code-workspace` file in a convenient local location.

TestFarm reports TestSuite paths such as `tests/EposApp/GeoDepth/Tomography/EPOSTESTS-2421/EPOSTESTS-2421.test`. These are paths within the Perforce checkout. Add the `TestSuits` folder once rather than adding individual test directories.

In source control, Git manages the TestFarm agent repository, while the Perforce extension manages the TestSuite and any other added directories that are part of your configured Perforce client. Workspace folders are independent roots; adding a folder does not change its source control or sync its files. Do not add large, unrelated parent directories.

**Git source control for the TestFarm agent repository:**

<img src="source-git.png" alt="VS Code Source Control showing the TestFarm agent Git repository and its pending change" width="360" />

**Perforce source control for the additional project directory:**

<img src="source-perforce.png" alt="VS Code Source Control showing Perforce changelists for the project directory" width="360" />

## 6. Configure the Perforce extension

Your environment should set `P4USER`, `P4PORT`, and `P4CLIENT` automatically. Verify them in a new VS Code integrated terminal on the SSH host:

```tcsh
printenv P4USER
printenv P4PORT
printenv P4CLIENT
```

Make sure all three values are present. `P4CLIENT` must identify a client whose root/view maps to `/users/<your user>/trunk/project/TestSuits`. If a value is missing, ask your Perforce or environment support team to correct the standard setup rather than guessing a value. Do not put a password or ticket in shell startup files, workspace settings, or files committed to Git; use your organization's approved authentication method.

These environment variables should normally be enough for the extension to connect. If they are present but the extension does not detect the connection, reconnect the VS Code SSH window so its extension host reloads the environment. If it still does not connect, set the values in the extension's settings:

1. Open VS Code Settings and search for `@ext:mjcrouch.perforce`.
2. Set **Perforce: User**, **Perforce: Port**, and **Perforce: Client** to the same values as `P4USER`, `P4PORT`, and `P4CLIENT`. Set **Perforce: Command** to `/users/gdadmin/trunk/project/src/gdscripts/trunk/p4`.
3. Use Workspace settings for a project-specific client, rather than adding these values to the tracked `test_farm_agent/.vscode/settings.json`. The corresponding JSON setting names are:

	 ```json
	 {
		 "perforce.user": "<your-perforce-user>",
		 "perforce.port": "<your-perforce-server-and-port>",
		 "perforce.client": "<your-perforce-client-name>",
		 "perforce.command": "/users/gdadmin/trunk/project/src/gdscripts/trunk/p4"
	 }
	 ```

Reload the VS Code window if needed, then check **View > Output > Perforce** for connection errors. Do not store a password or ticket in settings; use your organization's approved authentication method. Follow your team's checkout policy; opening a file does not itself authorize editing it.

## 7. Use the Azure DevOps MCP servers

This repository includes an MCP (Model Context Protocol) configuration at [`.vscode/mcp.json`](../.vscode/mcp.json). MCP lets Copilot Chat connect to external services and use their tools. When you open the repository root in VS Code, the workspace configuration makes these Azure DevOps MCP servers available to compatible Copilot Chat sessions:

- `azure-devops-EP_CONNECT` for the `pdgm` organization.
- `azure-devops-SAF` for the `aspentechnology` organization.
- `azure-devops-aspentechnology` for the `aspentech-alm` organization.

Each server is configured with the `work` and `wit` toolsets. Test Plans tools are not configured here. You may need to authenticate to Azure DevOps, and your account must have permission to access the requested organization and project. Review any tool-use or authentication prompts before proceeding.

The MCP configuration is already part of the repository, so users normally do not need to add the servers manually. Do not put personal credentials in `mcp.json`. If the servers do not appear in Copilot Chat, confirm that VS Code opened the repository root, then inspect the MCP server status/output in VS Code and reload the window if necessary.

## Copilot Basics

- Use **Ask** mode to explain code, investigate behavior, or discuss an approach. Use **Agent** mode when you want Copilot to work through a task using available tools, edits, and commands.
- Give relevant context: identify the file, group, project, date range, and desired output. Copilot does not automatically read every file in your workspace.
- Review proposed edits and the diff before accepting them. Check command and tool-use prompts before approving them, especially for operations that can change files or external data.
- Verify answers against source files or service links, and run suitable tests. Do not paste passwords, tokens, private keys, or other secrets into chat.

## 8. Exercises

### 8.1 TestFarm agent exercise

1. In Copilot Chat, select the `testfarm` agent. If authentication is required, complete the [TestFarm login](#optional-log-in-to-testfarm) first.
2. Choose a TestFarm group, such as `Geodepth_Smoke` or one your team works with. Ask: "Give me a report of all tests in `<group>` that ran on trunk in the last 7 days, including their latest status."
3. Review the report and ask which tests failed, including their failing steps, reasons, and error excerpts. Group reports only include EPOSTESTS tests that ran in the requested date range; widen the range if necessary.
4. Choose one failed EPOSTESTS test from the report and ask: "Why did `<EPOSTESTS-id>` fail? Show the failing step, error details, and run link." Ask follow-up questions about its failure history, such as when it last passed or when the failures began.
5. Compare the agent's explanation with the linked TestFarm run. If no tests failed, choose another group or a wider date range and try again.

The TestFarm agent uses `uv run tf-agent` for read-only queries. Reference-changing commands are deliberately not auto-approved and require explicit review and approval.

### 8.2 GitHub Copilot MCP exercise

1. Open the Command Palette with `Ctrl+Shift+P`. Search for **MCP: List Servers**, select `azure-devops-EP_CONNECT`, start it, and sign in to Azure DevOps if prompted.
2. In Copilot Chat's agent mode, open the tools picker and inspect the tools exposed by `azure-devops-EP_CONNECT`. Enable the tools needed for the query.
3. Choose an Azure DevOps project you can access, then ask: "Using `azure-devops-EP_CONNECT`, list all issues in `<project>` that contain `ES360` in their title or description and were updated in the last 30 days. Sort by most recently updated and include the ID, title, state, last updated date, and link. Do not modify anything."
4. Review the results and links. Ask the agent to state the date range used and whether any results were truncated or inaccessible. If the project uses a different work item type for issues, specify the appropriate type in a follow-up question.

This exercise queries Azure DevOps, not TestFarm. Results depend on your account's permissions and the fields and search capabilities available to the MCP tools.

### 8.3 VS Code exercise

This is a stretch goal if setup or the earlier exercises take longer than planned.

1. Choose a machine file you are authorized to use, for example your list of `giga-tlv` cluster nodes. Tell Copilot its path and format; for a list of hosts, specify whether it contains one hostname or SSH alias per line.
2. In Copilot Chat, select agent mode and ask:

	> Create a program in a local directory I choose that reads my machine file, connects to each listed node over SSH, and prints each node's total, available, and free memory. Use the existing SSH configuration, report unreachable nodes and continue, and do not change anything on the nodes. Explain how to run it and test it.

3. Review the proposed code and commands before allowing them to run. Check that the program uses your actual machine-file format, does not store passwords, and reports errors for individual nodes. Test with an authorized node or a small list first, then run it on the selected cluster and review the results.
4. Ask Copilot to create a VS Code task for running the program, and explain where the script and task configuration are stored. Use a workspace you control, not the Perforce checkout, unless your team intends to add the files there.
5. Ask Copilot for a keyboard shortcut that runs the task. Add the suggested binding through **Preferences: Open Keyboard Shortcuts (JSON)**, choose a key combination that does not conflict with your existing shortcuts, and test it. Confirm the shortcut runs the intended task and prints the memory status for all selected nodes.

Use your organization's approved SSH authentication and access policies. Do not paste passwords or private keys into Copilot Chat or store them in the script or VS Code settings.

## Troubleshooting

- **Remote-SSH:** Check **View > Output > Remote - SSH** for connection errors and confirm you can access your personal Linux machine. Reconnect after resolving authentication or network issues.
- **Perforce:** Check **View > Output > Perforce**, confirm `p4` is available on the SSH host, and verify `P4USER`, `P4PORT`, and `P4CLIENT` as described in section 6. A running extension still needs a valid mapped client and authentication.
- **Azure DevOps MCP:** Use **MCP: List Servers** to check the server status and output. A running server does not guarantee Azure DevOps authentication or project access; sign in when prompted and confirm your permissions.
- **TestFarm:** If the agent reports that you are not logged in, follow [TestFarm login](#optional-log-in-to-testfarm). Check the command output for errors, and widen a group query's date range if no tests appear. The `testfarm` agent only supports EPOSTESTS IDs.
- **Python and browser:** In the remote terminal, check `uv --version`, run `uv sync` from the repository root, and install Chromium as shown in section 4. Select the remote project's `.venv` interpreter in VS Code.

## Backup Examples

Use these historical snapshots for discussion if a live service or login is unavailable. They are not current results and are not a substitute for checking the linked services when access returns.

- **TestFarm:** A `Geodepth_Smoke` trunk report for August 28 through November 26, 2026 listed 30 tests that ran: 18 passed and 12 failed. Group reports cover only tests that ran in the requested window. Discuss how you would choose a failed test and ask for its failing step, error details, and run link; this snapshot does not contain those details.
- **Azure DevOps:** A November 29, 2026 read-only EP Connect query for `ES360` items updated in the preceding 30 days returned [bug 569836](https://dev.azure.com/pdgm/EP%20Connect/_workitems/edit/569836), "ES360 Crash - mismatch between send/recv", with state Closed and last updated November 25, 2026. Discuss which MCP tool was used, what fields the query searched, and how permissions or truncated results affect completeness.

## Optional: Log in to TestFarm

Only do this if you need to query live TestFarm results. The agent uses your own TestFarm account and saves its browser session under `chrome_profile/` in the repository.

In VS Code connected to the Linux host with Remote-SSH, open **Terminal > New Terminal**. This integrated terminal runs on the remote host. Change to the cloned repository root if needed, then run:

```tcsh
cd /path/to/test_farm_agent
uv run tf-agent login
```

If the remote host has a working graphical display, you can explicitly request the browser window with:

```tcsh
uv run tf-agent login --headed
```

Replace `/path/to/test_farm_agent` with the directory where you cloned the repository. `uv run` finds the project's environment and runs the CLI there. The login opens the TestFarm page in a browser on the remote host; complete the login in that window. This requires a graphical display on the host. For Remote-SSH without a graphical session, a hidden terminal username/password prompt followed by headless browser login is planned but not implemented yet. Until then, use the credential procedure in the project README. Do not paste credentials into chat, commit them, or share `chrome_profile/`; it contains the authenticated session.

You can make a simple read-only query after login:

```tcsh
uv run tf-agent status EPOSTESTS-2421 --branch trunk
```

## Optional: Run local checks

These checks do not require TestFarm access:

```tcsh
uv run pytest
uv run ruff check
```

## Workspace tips

- Keep `test_farm_agent` as the Git root and the EPOS checkout as a separate Perforce root.
- The repository root already includes its own `src/`, `tests/`, `reference/`, and `.github/` folders; you usually do not need to add those as additional workspace folders.
- `output/` and `chrome_profile/` are local runtime data, not source directories to add separately.
- A `.code-workspace` file can contain machine-specific absolute paths. Save it outside the repository unless the team intentionally maintains a portable shared workspace file.
- See the repository README for CLI commands, supported options, and safety details.