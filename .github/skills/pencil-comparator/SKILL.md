---
name: pencil-comparator
description: "Run PencilDBComparator in a terminal to compare tomography pencil databases. Use when asked to run the pencil comparator, compare pencil DBs, or investigate PencilDBComparator results. Use EPOSTESTS-2418's comparison parameters unless the user specifies otherwise."
---

# Pencil Database Comparator

Compare two pencil databases with the `PencilDBComparator` command-line tool.

## Safety

- Run `PencilDBComparator` directly. Do not run `compare_replace_pencil.py`, `compare_replace_matrix.py`, or any TestSuite wrapper for a manual comparison; replacement wrappers may rename or update maturity of reference data.
- Never run `RenameUtil`, `SetFileMaturity`, or any command that renames, replaces, deletes, or changes the maturity of a pencil database.
- EPOSTESTS-2418 uses the reference as `-pencilDB1` and the candidate/current result as `-pencilDB2`. Preserve this order.
- Do not guess the survey, EPOS user, reference, or candidate. Confirm they are supplied or resolve them from the specific test/run. If any value is ambiguous, ask before execution.
- Quote names containing spaces as one argument. Do not use wildcard expansion in the comparator command.

## EPOSTESTS-2418 Baseline

The test's `PencilCompare.csh` runs:

```csh
PencilDBComparator \
  -pencilDB1 "<task>_<version>_<compiler>_ref" \
  -pencilDB2 "<task>_<date>_<version>_<appendix>" \
  -detailed \
  -precision 0.01 \
  -abs_diff_thresh 10 \
  -epos_user <epos-user> \
  -sn "<survey>@<pns-host>"
```

These are the EPOSTESTS-2418 comparison parameters, not necessarily the executable's built-in defaults. `-abs_diff_thresh 10` is the maximum absolute-difference count allowed by the comparator's TestSuite usage. Do not add a relative threshold unless the user requests it or the target test does.

## Procedure

1. Identify the exact reference pencil, candidate pencil, EPOS user, and survey from the request or the test/run files. EPOSTESTS-2418 is at `tests/EposApp/GeoDepth/Workflow/Workflow_C/EPOSTESTS-2418/`; its test passes the survey and EPOS user as parameters and its `PencilCompare.csh` shows the expected naming and flags.
2. Verify both pencils are available and are distinct. If you search a directory to locate them, display the candidates and only proceed when the pairing is unambiguous.
3. If option behavior is unclear, invoke `PencilDBComparator -h` with the required `-epos_user` supplied; without an EPOS user the program aborts before showing help. Do not experiment with a comparison command using guessed inputs.
4. Run the direct command using the confirmed inputs and EPOSTESTS-2418 flags, or the exact parameters requested by the user. Comparisons can take several minutes; run in the foreground, allow it to finish, and do not infer success from a quiet terminal or start a duplicate run. If execution is returned as still running, wait on that same terminal until its final output and exit code are available.
5. Report the exact command, exit code, result, and comparator output. Distinguish missing inputs or startup errors from a completed comparison that found differences.
