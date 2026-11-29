---
name: rename-pencil
description: "Rename an EPOS pencil database with RenamePencil. Use when asked to rename a pencil, change a pencil database name, or run RenamePencil."
---

# Rename Pencil

Rename an existing EPOS pencil database with the `RenamePencil` command-line tool.

## Safety

- This operation mutates EPOS data. Do not run it automatically from an ambiguous request.
- Obtain explicit confirmation of the complete operation before execution: survey, EPOS user, line ID when supplied, pencil database identifier, and updated name.
- Do not guess the survey, EPOS user, pencil database, line ID, or updated name. The pencil database may be specified by numeric ID or exact name.
- Verify that the updated name is different from the current name and is the exact name the user approved.
- Run `RenamePencil` directly. Do not use `compare_replace_pencil.py`, `RenameUtil`, `SetFileMaturity`, or any comparator wrapper.
- Do not treat a successful process exit as proof that the rename is safe; report the command, exit code, and tool output exactly.

## Command

```text
RenamePencil \
  -sn "<survey-name>" \
  -epos_user <epos-user> \
  [-line_ID <line-id>] \
  -pencilDB <pencil-id-or-exact-name> \
  -updatedName <exact-new-name>
```

`-line_ID` is optional according to the program help. Preserve it when the test or user provides one. Quote survey or pencil names containing spaces as one argument.

## Procedure

1. Resolve the exact pencil, survey, EPOS user, optional line ID, and new name from the request or the specific TestFarm run.
2. Present the exact planned command and wait for explicit user confirmation before running it.
3. Run the direct command in the foreground and wait for its final output and exit code.
4. Report whether the command completed, including the exit code and any tool output. Do not claim that the pencil was renamed if the command fails or its result is ambiguous.