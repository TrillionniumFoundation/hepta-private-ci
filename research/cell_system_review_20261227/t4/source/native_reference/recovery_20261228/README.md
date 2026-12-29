# T4 native source restoration, 2026-12-28

The archived `prepare.py` failed with `FileNotFoundError` because it hashes a
sibling `kernel.hiaasm` that the T4 source package did not include. This failure
was reproduced before the restoration. The existing native update path could
still load its retained ELF; the failure affected standalone workload preparation.

The restored file is the exact 4,205-byte source from commit
`ba07f07097de1d64331057398fdab0dce1e9a08f`, already cited by the T4 source README.
Its original path is `tools/cells/hia_plasticity_q32_20261226/kernel.hiaasm`.
The SHA-256 `e18fc0e6fd7a068e556eed8a10db67a82705880eb37b2671d4d13ffc3f85fa27`
matches both the original frozen protocol and original retained-artifact record.
`ORIGIN.json` records the exact commit, paths, Git blob identities and reproduced
failure. The three `UPSTREAM_` files retain their original bytes from that commit.

The original T4 `SOURCE_LOCK.json` and all 14 of its members remain byte-for-byte
unchanged. The original ELF remains
`89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.
This is an additive source recovery after the original experiments, not a change
to their frozen sources, generated cloud bundles, protocols or results. No ELF
rebuild or new compiler refinement proof is claimed.

## Executed regression

`validation/REGRESSION.json` records a successful 2.505-second regression:

- Every original source-lock member and the source-to-ELF evidence binding passed.
- Regenerated `PROTOCOL.json` and `WORKLOAD.json` match the original frozen bytes.
- The sealed x86-64 ELF returned 10,337 exact results against the integer oracle:
  337 frozen returning cases and 10,000 supplemental cases.
- All 126 frozen trapping cases aborted with SIGABRT in separate bounded children.
- No native mismatch occurred; all four required memory seals were read back.

The actual arithmetic calls execute retained HIA-generated machine code. Python
performs the oracle, workload generation, process control and comparison. These
finite checks do not prove all-input refinement, training gains or production RSI.

From the repository root, use a new output directory to replay:

```bash
python3 -B research/cell_system_review_20261227/t4/source/native_reference/verify_recovery.py \
  --out /tmp/hepta-t4-native-recovery-replay
```

The runner checks the original source lock before executing, refuses to overwrite
an evidence directory, and retains both subprocess logs, time limits and native
qualification output.
