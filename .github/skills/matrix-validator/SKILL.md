---
name: matrix-validator
description: "Run the MatrixValidator terminal tool on a sparse A tomography matrix. Use when asked to validate a matrix, inspect matrix integrity, run MatrixValidator, or explain its validation sections and options."
---

# Sparse A Matrix Validator

Run `MatrixValidator` directly in a terminal to validate a sparse A matrix file. The validator reads the supplied matrix and writes its log under the requested log directory; it is not the comparison tool (`TomoMatricesComparator`).

## Required input

- `-path <MatrixPath>` is required. Do not guess, glob-expand, or choose a matrix path when multiple candidates are possible. Resolve it from the user's request or relevant TestFarm test/run, verify it exists, and confirm the exact path if ambiguous.
- If a test or run is specified, inspect its `.test` and script/log to identify the actual sparse A matrix output; do not assume any `.tmf` file is the matrix to validate.

## Validation sections

If no section flag is given, `MatrixValidator` validates all sections. To limit validation, pass one or more of:

| Flag | Section |
|---|---|
| `-matrix` / `-m` | Matrix elements |
| `-matrixheader` / `-mh` | Matrix header |
| `-deltat` / `-dt` | Delta T vector |
| `-metadata` / `-t` | Matrix metadata |
| `-metadataheader` / `-th` | Matrix metadata header |
| `-rowpointer` / `-rp` | Matrix row pointer data |

## Options (from `MatrixValidator -h`)

| Option | Meaning | Help-reported default |
|---|---|---|
| `-CPUs <n>` | Number of threads | `1` |
| `-memory <MB>` | Memory limit while reading, in MB | `2 MB` |
| `-log_dir <dir>` | Directory for the log directory and file | Not specified |
| `-allowsubnormal <val>` / `-s <val>` | `0` disallows subnormal numbers; nonzero allows them | Allow subnormals |
| `-float` / `f` | Print float implementation details | Not specified |
| `-double` / `d` | Print double implementation details | Not specified |
| `-help` | Display help | N/A |

Keep the tool's reported defaults unless the user requests changes. Do not pass an unverified large matrix a low memory limit; if it fails for memory, report the error and ask before increasing the requested resource budget.

## Procedure

1. Confirm the exact sparse A matrix path. Use read-only inspection (for example `ls -l -- "<path>"`) to verify the file exists.
2. Construct a command with the required `-path`. When no section flags are passed, all validation sections run:

   ```sh
   MatrixValidator -path "/absolute/path/to/matrix" -CPUs 1 -memory 2 -log_dir "/path/to/log-directory"
   ```

3. If the user asks for only selected sections, include those explicit section flags. Do not infer the requested validation scope.
4. Run the command, capture its exit code and output, then report whether validation passed, which sections were checked, and where the log was written. Validation can take several minutes for large matrices; run in the foreground, allow it to finish, and do not infer success from a quiet terminal or start a duplicate run. If execution is returned as still running, wait on that same terminal until its final output and exit code are available. If it fails, distinguish invalid/missing path, validation errors, and resource errors.
5. Do not modify the matrix or call any rename, replacement, or maturity-changing utilities.

## Help behavior

`MatrixValidator -h` prints its option description but also reports that `-path` is required and aborts. The help output observed in this environment listed `-help` as the help option. If the user requests help, provide the captured option list rather than repeatedly running a pathless command.
