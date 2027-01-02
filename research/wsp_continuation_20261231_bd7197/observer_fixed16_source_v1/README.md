# Symmetry readback observability patch v1

This is a frozen source proposal and a bounded, synthetic 16-case regression package. No fixture has run. No installed release, profile, account, SQL state, remote job, or scientific namespace was modified.

The actual failure remains unresolved: four PUT calls returned, then archive readback raised OSError without errno, HTTP status, or subphase. Later four-object absence is a current observation, not historical nonexecution or termination. See docs/PROOF_AND_SCOPE_ZH.md.

Files:
- baseline/: exact original installed adapter, phase recorder, upload observer, and official ContentsClient.
- patched/: shadow adapter and bounded readback observer.
- metadata/ADAPTER_MINIMAL.diff and EXACT_SOURCE_DELTA.json: the five exact edits, with mechanical inverse validation.
- tests/FIXED_CASES.json: all 16 predeclared outcomes.
- tests/finite_regression.py: exact three-method AST comparisons with explicit HTTP/contents/temp-file mocks.
- tests/run_once.py: single-process, create-only, bounded local runner requiring a new Root admission and actual runtime binding.
- PROTOCOL.json: limits, raw-prefix collection, and unchanged gates.
- SOURCE_FREEZE.json: exact package inputs.
- ROOT_ADMISSION.template.json: false, not runnable as an admission.

Future execution requires a new task-owned package root, exact source/runtime identity, Root's affirmative offline-only admission and a 10-second external timeout. Collect the entire actual_once directory on success or failure; a direct deadline exit may leave only INTENT and fsynced record prefixes. No retry is authorized.

The proposed observer records future bound GET/readback metadata and preserves the original exception and whole-archive byte/SHA gate. It cannot establish compatibility with a real server, restore an old request, grant execution, or turn mock success into a cloud-workflow success.

Original evidence custody is referenced by digest and Library ID in SOURCE_BINDINGS.json. Sensitive session/capability records and original private input bytes are not included in this source package. All secret probes in the fixtures are fixed synthetic strings.
