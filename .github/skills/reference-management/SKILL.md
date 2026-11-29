---
name: reference-management
description: "Plan or perform guarded EPOS data-file renames and maturity changes with RenameUtil and SetFileMaturity. Use when an EPOSTESTS reference needs to be changed, promoted from a run, renamed, or set to Gold maturity."
---

# EPOS Reference Management

Use `tf-reference` for reference renames and maturity updates. Never call `RenameUtil`, `SetFileMaturity`, or TestSuite `compare_replace_*` scripts directly. The TestSuite wrappers can replace references automatically after comparison, bypassing this approval flow.

## Information gathering

Before planning an operation:

1. Identify the EPOSTESTS task and, for a run output, its exact TestFarm run ID.
2. Inspect the task's `.test` file and referenced scripts to determine the data type, `-file_type`, optional line ID, survey, and naming convention. Use the specified run's logs/output names to identify the actual candidate file. Do not select an arbitrary newest file.
3. Set the survey as `SurveyName@pns-host`; the suffix is the PNS host. `tf-reference` derives `PNS_HOST` from this survey value and scopes it to its subprocesses, so do not issue a separate `setenv`.
4. Determine the source name, destination reference name, EPOS user, and desired maturity. Preserve exact names including spaces. If any value or file type is ambiguous, ask the user.
5. Do not promote results merely because a comparator failed. Confirm the candidate is valid with the user or an appropriate review/comparison first.

## Flows

All commands are dry-run by default and print the exact RenameUtil/SetFileMaturity commands plus an exact confirmation phrase. Show this plan to the user and obtain explicit approval before applying it.

### Rename only

```tcsh
uv run tf-reference rename --survey SurveyName@pns-host --epos-user USER \
  --file-type trace --old-name SOURCE --new-name DESTINATION [--line-id ID]
```

### Maturity only

```tcsh
uv run tf-reference maturity --survey SurveyName@pns-host --epos-user USER \
  --file-type trace --file-name NAME --maturity Gold [--line-id ID]
```

### Rename and set maturity

```tcsh
uv run tf-reference promote --survey SurveyName@pns-host --epos-user USER \
  --file-type tomo --old-name SOURCE --new-name REFERENCE --maturity Gold [--line-id ID]
```

For matrices, TestSuite examples use `-file_type tomo` and commonly require `-lid`; traces use `trace`. `RenameUtil -h` lists `trace|tomo|tt`; use only a type supported by the target data and test helper.

## Apply and verify

1. First run the selected command without `--apply`. Review its plan, especially survey/PNS host, file type, line ID, old/new names, and maturity.
2. Ask the user to explicitly approve the exact plan. Do not treat an earlier request to diagnose a test as approval to mutate its references.
3. Rerun the same command with `--apply --confirm "<exact confirmation phrase from the plan>"`. This command is intentionally not auto-approved in workspace settings; allow the terminal approval prompt to reach the user.
4. `promote` runs RenameUtil first. It proceeds to SetFileMaturity only if RenameUtil output contains the expected `was renamed to <new-name>` confirmation. If rename is not confirmed, it stops without changing maturity. If maturity fails after a successful rename, report the partial state; do not automatically rename back.
5. Report both command outputs, exit status, and final file name/maturity. Never claim completion if the command failed or did not confirm the requested state.
