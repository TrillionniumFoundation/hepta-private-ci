# Installed HIA arithmetic support audit

This directory imports the pinned, unchanged independent decoder to audit the
already-retained Bayes Core/object/final ELF. It does not modify the installed
service or prove native refinement. The two unsupported Core operations remain
checked unsigned multiplication and division.

From the repository root:

~~~bash
python -B tools/hcsn/direct_programmed_stem_20261227/r2/dynamics/hia_lowering_audit/audit.py \
  --source-root tools/hcsn/direct_programmed_stem_20261227/r2/dynamics/hia_lowering_audit/upstream_e8e4620 \
  --evidence research/hcsn_direct_programmed_20261227/r2/dynamics/hia_lowering_audit/evidence \
  --output /tmp/hcsn-hia-lowering-audit-rerun
~~~

Requirements: Python standard library and objdump. Original upstream files are
retained byte-for-byte; their existing imports and formatting are intentional.
The report, source provenance, raw tool worker responses, actual artifacts and
machine-readable audit are in the matching research directory. Subsequent
implementation candidates belong in a separate directory and have separate
checker identities.
