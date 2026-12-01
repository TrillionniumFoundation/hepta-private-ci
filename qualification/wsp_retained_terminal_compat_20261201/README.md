# Terminal-only compatibility qualification — DRAFT

This directory contains source and a reviewable protocol, not an execution
authorization. `run.py`, `owner.py`, and `external_wait.py` reject the DRAFT
status. Private path bindings, new provider identity, cache delivery, and ELF
delivery remain unset. No tests, scientific calls, or provider submission were
performed to create this directory; source AST parsing and byte comparisons
are the only local verification.

The implementation reuses 17 unchanged scientific/utility source files, changes
four entry/consumer files, adds three adapters, and copies the original
`native_once.py` byte for byte. The original P_ALL supervisor and RN49 core are
unchanged. `SOURCE_CHANGES.json` and `SCIENCE_DELTA.diff` identify the complete
source difference from the original failed numeric235 bundle.

The existing standalone ELF has been recovered from its original 11-member
artifact, with complete CRC/SHA readback and no execution. Original terminal
controls executed a different test ELF; a later manufactured interface
qualification actually executed this standalone ELF. These facts are separate
from the new retained32 qualification, which has not run.

Review the following new or changed files first:

- `source/terminal_bridge.py`: fixed binary ABI, leaf lifecycle, complete
  returned frame preservation, word mapping, and native metadata.
- `source/cached_prefix.py`: prior FAILED/closed-owner/source/input binding and
  the single cached X/H/raw4 prefix.
- `source/qualify.py`: 64 complete old-frame barriers before the 96 RN49 paths.
- `source/run.py`: public-before-private sequence and inclusive CPU budget.
- `source/owner.py` and `source/native_retention.py`: whole-group cleanup and
  the native prefix archive.
- `source/external_wait.py`: only its new identity token and schema differ.
- `source/PROTOCOL.json`: all input/source pins, exact census, and unchanged
  limits; `THEORY.md` explains the scientific scope.

The original private protocol itself is retained locally, not copied into the
public source tree. Its whole pin and all original source pins are included.
Source changes do not rewrite any earlier failure, library object, or request.
