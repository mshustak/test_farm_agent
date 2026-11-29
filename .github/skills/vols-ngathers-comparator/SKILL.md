---
name: vols-ngathers-comparator
description: "Run VolsNGathersComparator in a terminal to compare tomography volumes and/or gathers. Use when asked to run the volume/gather comparator, compare seismic volumes or gathers, or investigate VolsNGathersComparator results. Use the EPOSTESTS-2421 wrapper settings unless the user specifies otherwise."
---

# Volumes and Gathers Comparator

Compare paired seismic volumes and/or gathers with `VolsNGathersComparator`.

## Safety

- Run `VolsNGathersComparator` directly. Do not run `compare_replace_seismic.py` or another replacement wrapper for a manual comparison: the TestSuite wrapper may rename candidate outputs to references and set their maturity after a comparison passes.
- Never run `RenameUtil`, `SetFileMaturity`, or any command that renames, replaces, deletes, or changes the maturity of a file.
- Do not guess the survey, EPOS user, reference, candidate, or pairing. Confirm the exact inputs from the request or the test/run. If any input is ambiguous, ask before executing.
- The two input lists must be the same length and every pair must be of the same type and geometry. Use either IDs or names for each list pair, not both.
- Quote each name containing spaces as one shell argument. Do not use wildcard expansion in comparator arguments.

## EPOSTESTS-2421 Baseline

EPOSTESTS-2421 compares six output volumes (no gathers). Its Verify step calls `compare_replace_seismic.py`, whose default volume thresholds are:

| Flag | EPOSTESTS-2421 baseline | Meaning |
|---|---:|---|
| `-vols_abs_thresh_list` | `-1` | Ignore absolute-difference threshold |
| `-vols_rel_thresh_list` | `0.5` | Relative difference threshold |
| `-vols_abs_thresh_failures` | `-1` | Ignore allowed absolute-threshold failure percentage |
| `-vols_rel_thresh_failures` | `0.1` | Allow up to 0.1% failed relative comparisons |
| `-vdomain` | `DEPTH` | Vertical domain |
| `-line_ID` | `1` | Line ID |

These are the wrapper settings used by the EPOSTESTS-2421 test, not necessarily the comparator executable's built-in defaults. In `VolsNGathersComparator`, `-1` means ignore that threshold. The help states that threshold values are in `[0, 100]`, and without a failed-comparison allowance, one failed comparison makes the pair fail.

The EPOSTESTS-2421 Verify step pairs reference/candidate versions of six volumes: Residual Velocity, Updated Velocity, Updated Delta, Residual Delta, Updated Epsilon, and Residual Epsilon. Build the two lists from the exact test run's names and keep the same ordering on both sides.

Example command shape (replace every placeholder with the verified pair):

```sh
VolsNGathersComparator \
  -epos_user "<epos-user>" \
  -sn "<survey>@<pns-host>" \
  -vdomain DEPTH \
  -line_ID 1 \
  -vols_name_list1:6 "<reference-1>" "<reference-2>" "<reference-3>" "<reference-4>" "<reference-5>" "<reference-6>" \
  -vols_name_list2:6 "<candidate-1>" "<candidate-2>" "<candidate-3>" "<candidate-4>" "<candidate-5>" "<candidate-6>" \
  -vols_abs_thresh_list -1 \
  -vols_rel_thresh_list 0.5 \
  -vols_abs_thresh_failures -1 \
  -vols_rel_thresh_failures 0.1
```

For a single volume, use `-vols_name_list1:1 "<reference>" -vols_name_list2:1 "<candidate>"`. For gathers, use the corresponding `-gathers_*` list and threshold flags; don't supply volume flags for a gather-only comparison.

## Available Options

`VolsNGathersComparator -h` documents:

- Required common arguments: `-sn <survey>` and `-epos_user <user>`.
- Optional common arguments: `-line_ID <id>` and `-vdomain DEPTH|TMIG|TIME` (help reports `DEPTH` as its default).
- Volume input pairs: `-vols_id_list1:n` / `-vols_id_list2:n`, or `-vols_name_list1:n` / `-vols_name_list2:n`.
- Gather input pairs: `-gathers_id_list1:n` / `-gathers_id_list2:n`, or `-gathers_name_list1:n` / `-gathers_name_list2:n`.
- Volume thresholds: `-vols_abs_thresh_list`, `-vols_rel_thresh_list`, `-vols_abs_thresh_failures`, `-vols_rel_thresh_failures`.
- Gather thresholds: `-gathers_abs_thresh_list`, `-gathers_rel_thresh_list`, `-gathers_abs_thresh_failures`, `-gathers_rel_thresh_failures`.
- Other: `-gathers_check_headers`, `-diff_precision`.

A threshold may be a single value shared by all pairs or a list matching the number of input pairs. `-diff_precision` filters out locations whose difference is smaller than the supplied value.

## Procedure

1. Identify the exact reference and candidate lists, survey, and EPOS user from the specified test/run. Confirm list lengths match and pairs correspond in the same order.
2. Verify named input files or database names are available; show candidates if discovery is needed, and stop if more than one pairing is plausible.
3. Run `VolsNGathersComparator -h` if an option's meaning is unclear. The help command is available without extra required arguments.
4. Execute the direct comparator with explicit input lists and EPOSTESTS-2421 baseline thresholds unless the user requests different values. Comparisons can take several minutes; run in the foreground, allow it to finish, and do not infer success from a quiet terminal or start a duplicate run. If execution is returned as still running, wait on that same terminal until its final output and exit code are available.
5. Report the exact command, exit code, output, and whether the comparison passed. Distinguish missing inputs and invalid parameters from actual comparison differences. Do not replace references automatically or suggest accepting candidate data without explicit user direction.
