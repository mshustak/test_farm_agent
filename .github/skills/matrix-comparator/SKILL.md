---
name: matrix-comparator
description: "Run the TomoMatricesComparator CLI to compare tomography matrix files. Use when asked to run the matrix comparator, compare .tmf/TomoMatrices files, or investigate matrix differences. Use the EPOSTESTS-2200 thresholds unless the user specifies otherwise."
---

# Tomography Matrix Comparator

Run a read-only comparison of two tomography matrix files using `TomoMatricesComparator`.

## Safety

- Run `TomoMatricesComparator` directly. Do not run `compare_replace_matrix.py`, `CompareMat.csh`, or other TestSuite wrappers for a manual comparison. Some wrappers rename the new matrix to the reference name and set its maturity after a successful comparison.
- Never run `RenameUtil`, `SetFileMaturity`, or any command that renames, replaces, deletes, or changes the maturity of a matrix.
- Do not guess which input is the reference. `-first_mat` is the reference; `-second_mat` is the candidate. Confirm both paths/names and that they identify distinct matrices before comparing. If either is ambiguous, ask for clarification.
- Quote each matrix path/name as one shell argument. Do not use wildcard expansion in the comparator command.

## EPOSTESTS-2200 Baseline

EPOSTESTS-2200's `compare_replace_matrix.py` uses the following comparator arguments:

```text
-rel_threshold 0.01 -abs_threshold 0.1 -abs_failed_threshold 1 -rel_failed_threshold 0.01 -compare_type s -memory 80000
```

These are the EPOSTESTS-2200 baseline values, not claimed CLI defaults. Unless the user requests other thresholds or a different comparison mode, use them in this order:

```sh
TomoMatricesComparator \
  -first_mat "<reference-matrix-path-or-name>" \
  -second_mat "<candidate-matrix-path-or-name>" \
  -rel_threshold 0.01 \
  -abs_threshold 0.1 \
  -abs_failed_threshold 1 \
  -rel_failed_threshold 0.01 \
  -compare_type s \
  -memory 80000
```

If the user asks for the exact threshold values from `CompareMat.csh` rather than the EPOSTESTS-2200 verification flow, that script uses only `-abs_threshold 0.1 -rel_threshold 0.01`; clarify which baseline they intend if needed.

## Procedure

1. Identify the reference and candidate matrix paths/names from the user's request or relevant test/log. For an EPOSTESTS case, inspect its `.test` and comparator scripts/logs to learn the expected names. EPOSTESTS-2200's build writes a date/version/compiler-specific `*A.tmf` under the survey's seismic directory; do not assume the comparison wrapper's selected file is correct without verifying it.
2. Inspect the inputs read-only (for example `ls -l -- "<path>"`) and make sure both exist. If using a directory search to discover files, show candidates and select only when the reference/candidate pairing is unambiguous.
3. Run `TomoMatricesComparator -h` only if options need confirmation; help lists `-first_mat`, `-second_mat`, `-memory`, `-line`, `-diag`, `-abs_threshold`, `-rel_threshold`, `-abs_failed_threshold`, `-rel_failed_threshold`, `-output`, `-elements`/`-n`, `-compare_type e|s|r`, and `-ata_compare`.
4. Execute the comparator with the confirmed inputs and chosen thresholds. If `-output` is requested, write the CSV only to the user's specified location. Comparisons can take several minutes; run in the foreground, allow it to finish, and do not infer success from a quiet terminal or start a duplicate run. If execution is returned as still running, wait on that same terminal until its final output and exit code are available.
5. Report the exact command, exit code, comparator result, and any relevant difference summary. Distinguish a failed comparison from missing/unreadable inputs or a command error; never recommend replacing the reference merely because a comparison failed.
