# Independent synthetic known-law audit

This directory contains a Python standard-library checker for the frozen full
`synthetic-joint-control-v1` experiment. It does not import or execute the producer.
The checker and its tests write under the restored `independent/` directory
described below. ZIP members are read in memory; no archive paths are extracted
to the filesystem.

The supported full profile is 2,048 training-seed replications, sample sizes
8/32/128/512 and 41 contexts. It requires exactly 335,872 canonical count rows,
accounting for 57,098,240 observations. Each identity, seed formula, integer count,
row sum and endpoint support condition is checked. The seed schedule is checked;
the random draws producing those counts are not replayed or authenticated.

For each seed and method, the checker derives decisions from the original counts
using direct bounded exponential sums. It then evaluates the selected actions
under the declared synthetic population law. It independently reconstructs:

- Root CE: negative log of the uniform context mean of selected true moments.
- Mean conditional CE: uniform context mean of selected true conditional CEs.
- Training-seed mixture root CE: negative log of the mean root moment over seeds.
- Root and conditional regret, policy bits, wrong-action rates, estimator errors,
  distribution summaries, paired differences, normal Monte Carlo mean intervals,
  and Wilson action-rate intervals.

Floating comparisons use absolute tolerance 1e-11 and no relative tolerance.
Identities, policy bits, integer fields, schemas and record sets must match exactly.
Statistical intervals reproduce the producer's descriptive/approximate conventions;
they are not deterministic error bounds. Fixed always-STOP=-0.2 is reported as an
additional declared baseline without changing the producer or choosing a baseline
from the observed outcomes.

The nine ZIP members must match the exact allowlist. The eight producer manifest
receipts are checked for SHA-256 and byte size; the manifest's own hash and size
are separately recorded in the audit report. The archive and expanded ZIP total
are each capped at 32 MiB. Counts gzip expansion is capped at 32 MiB and root JSON
gzip expansion at 16 MiB, with additional per-member limits in the checker.

## Restore and audit the archived inputs

The four large historical files are retained in the fixed Git source commit
`8ff72549f6972c29fa4466e1b77be918ad353b83`. The repository keeps the small
[identity manifest](../../../../qualification/native-joint-20261223/EVIDENCE.json) and
[restorer](../../../../qualification/native-joint-20261223/restore_evidence.py).
The restorer also copies the four original reader inputs byte for byte, including
the producer source used by the tests; it does not execute that producer.

Run these commands from the repository root. The local Git object database must
already contain the fixed source commit and its complete objects. The restorer
does not fetch from the network. Its default repository is the root two levels
above its containing `qualification/native-joint-20261223` directory;
`--repository` can instead name an independently restored complete Git backup.
Choose a fresh output outside the checkout:

```sh
hepta_restore_parent=$(mktemp -d /tmp/hepta-native-joint.XXXXXX)
python3 -B qualification/native-joint-20261223/restore_evidence.py \
  --output "$hepta_restore_parent/restored"
hepta_native_joint="$hepta_restore_parent/restored/experiments/multimodal_output_portfolio/native_joint_20261223"
python3 -B "$hepta_native_joint/independent/audit_experiment_tests.py"
python3 -B "$hepta_native_joint/independent/audit_experiment.py" \
  "$hepta_native_joint/cloud/local_fallback/experiment_bundle.zip" \
  --output-dir "$hepta_native_joint/independent/restored_audit"
```

The checker requires its output to be a fresh subdirectory of its own
`independent/` directory. The commands preserve that constraint in the external
restored copy. `RESTORE_RECEIPT.json` binds the eight restored files; it records no
experiment or reader execution. The next two commands separately run the
unchanged deterministic tests and full historical-count audit.

Existing `checker_freeze.json`, run manifests and historical audit reports retain
their original paths and byte identities. Their recorded historical locations do
not identify new files in the current checkout. New audit outputs remain separate
from the restored historical `full_local_fallback_audit/recomputed_per_seed.csv.gz`.

The deterministic qualification is recorded in `qualification_summary.json`.
`checker_freeze.json` records the checker/test hashes, qualification result and
local freeze time. The author had read producer source and had been told the full
bundle existed and several aggregate results before freezing this checker. This
is not blind preregistration. Local timestamps are not external attestations.

This audit validates synthetic known-law arithmetic and artifact consistency. It
does not establish real multimodal training, quality gains, platform identity or
cloud execution. Provider receipts are separate. The producer's separate numerical
validation battery is hash-bound and its passed flag is checked, but that entire
logsumexp/gradient battery is not independently rerun by this checker.
