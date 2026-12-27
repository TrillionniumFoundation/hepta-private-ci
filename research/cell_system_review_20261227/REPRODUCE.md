# Recheck saved evidence or run a distinct new study

Run these commands from the repository root. The retained source, observations,
and negative outcomes must remain unchanged. A saved-evidence recheck does not
train or invoke the native image; a new experiment does.

## Reconstruct the saved directory layouts

This script creates a new temporary directory, copies the frozen T4 source,
and extracts only regular files with safe relative paths. The T4 archive holds
results and source-lock metadata; the actual source is separately in `t4/source`.

```python
from pathlib import Path
import shutil
import tarfile
import tempfile

review_root = Path("research/cell_system_review_20261227").resolve()
task_dir = Path(tempfile.mkdtemp(prefix="hepta-saved-review-"))
t4_payload = task_dir / "t4" / "payload"
shutil.copytree(review_root / "t4/source", t4_payload)
t5_attempt = task_dir / "t5"
t5_attempt.mkdir()
t6_attempt = task_dir / "t6"
t6_attempt.mkdir()
for archive, destination in [
    (review_root / "t4/local/hepta_t4_artifacts.tar.gz", t4_payload),
    (review_root / "t5/local/t5_raw_results.tar.gz", t5_attempt),
    (review_root / "t6/local/t6_raw_results.tar.gz", t6_attempt),
]:
    with tarfile.open(archive) as stream:
        for member in stream.getmembers():
            name = Path(member.name)
            if not member.isfile() or name.is_absolute() or ".." in name.parts:
                raise ValueError(member.name)
        stream.extractall(destination, filter="data")
shutil.copy2(
    review_root / "t4/local/t4-CLOUD_EXECUTION.json",
    t4_payload.parent / "t4-CLOUD_EXECUTION.json",
)
print(task_dir)
```

Use the printed directory in these independent, read-only verifier commands:

```text
python3 -B research/cell_system_review_20261227/t4/local/verify_results.py TASK_DIR/t4/payload
python3 -B research/cell_system_review_20261227/t5/local/verify_results.py research/cell_system_review_20261227/t5 TASK_DIR/t5
python3 -B research/cell_system_review_20261227/season_review/verify_saved_season.py research/cell_system_review_20261227/season_review/inputs
```

Compare the retained Colab archive to the reconstructed local payload:

```text
python3 -B research/cell_system_review_20261227/t4/colab/compare_t4_outputs.py --archive research/cell_system_review_20261227/t4/colab/hepta_t4_artifacts.tar.gz --local TASK_DIR/t4/payload/results --source research/cell_system_review_20261227/t4/source --out TASK_DIR/colab-comparison.json
```

`TASK_DIR` is a placeholder for the printed absolute directory. Verifiers
retain all outcomes and report actual discrepancies; they do not manufacture
new samples or production adoption evidence.

## Run a new T5 attempt

```text
python3 -B research/cell_system_review_20261227/t5/run_bounded.py /tmp/new-owned-T5-attempt
```

The output directory must not exist. This launches a new bounded Linux x86-64
study and performs new native calls. It validates the original source lock,
retains partial outputs on failure, and checks source identities after exit.
It does not replace the archived observations. The kernel is Linux/x86-64;
this command does not establish support on a different ABI or platform.

## Production regression checks

From `codex-rs`, use the repository-native entry point:

```text
just test -p codex-hepta-plasticity --locked --retries 0
```

The standard-workspace result in `validation/generator_workspace` already
records a fresh 86/86 pass with unchanged manifests and all pinned Git revisions
resolved. It is the target crate's suite, not every repository suite.

From the repository root, the scale-result shape checks are:

```text
python3 -m unittest discover -s qa/meta-network-scale -p test_scale_matrix.py -v
```

The checked-in before/after logs retain the actual 16-test regression result.

## Independently recheck the saved T6 result

After the extraction above, run from this Git checkout with the frozen commit
`9f1ae4287ce04762858634d5551618aa94c6cfb4` available in its object database:

```text
python3 -B research/cell_system_review_20261227/t6/local/independent/hepta-cell-222d-t6-results-review.py --repo REPOSITORY_ABSOLUTE_PATH --attempt TASK_DIR/t6 --old-t5 TASK_DIR/t5/results --remote-evidence research/cell_system_review_20261227/t6/local/independent/hepta-cell-222d-t6-results-review.remote.json --output TASK_DIR/t6-independent-review.json
```

`REPOSITORY_ABSOLUTE_PATH` must be the absolute path of this checkout; the
retained verifier compares resolved file paths against that repository root.
`TASK_DIR` is the absolute temporary directory printed by the extraction script.

The verifier checks frozen Git blobs, all native journal returns using a
separate integer oracle, all saved candidate decisions, high-precision
objective/derivative bounds, the old-cycle baseline and every fresh assessment.
It never invokes the native image or generates training data. Its new output
is a separate recheck record and does not replace the delivered review JSON.
The archived supplemental `hepta-cell-222d-t6-results-review.accounting.py`
is the exact originally executed accounting script and retains the original
local paths; its saved results are included in the delivered review JSON.
The main verifier provides portable command-line paths as shown above.

The raw T6 archive identity and every extracted member are recorded in
`t6/local/MANIFEST.json`. Original T6 code remains in `t6/`, with its dependencies
bound by the preexecution source lock. Do not edit locked source to reproduce
an observation, and do not replace retained failed or worsened outcomes.

## Recompute the saved global proof partition

The portable verifier checks the original decoded input hashes, all 24 frozen
T6 source files, exact interval coverage, the endpoint/root/gap derivation and
every one of the 1,089 final negative-curvature leaves. It does not repeat the
adaptive search, generate data, train or invoke the native image.

```text
python3 -B research/cell_system_review_20261227/t6/static_math/portable/hepta-cell-222d-t6-verify-static-portable.py --repo REPOSITORY_ABSOLUTE_PATH --local-result research/cell_system_review_20261227/t6/static_math/hepta-cell-222d-t6-stationarity-review.json --global-result research/cell_system_review_20261227/t6/static_math/hepta-cell-222d-t6-global-static-review.json.gz --ad-helper research/cell_system_review_20261227/t6/static_math/hepta-cell-222d-t6-stationarity-review.py --output TASK_DIR/new-static-verification.json
```

The output parent must exist and the output file must be new. The explicitly
supplied AD helper must match its original SHA256; it is imported unchanged.
The command works from a relocated checkout and accepts either plain or
gzip-compressed original result JSON. Historical absolute paths are treated as
provenance labels, not opened as input locations. POSIX and Python 3.10 or newer
with the standard library are required.

The retained validation used a separately located frozen source tree and
recomputed 1,155 point/interval queries, including all final leaves, in
62.349109 CPU seconds and 101.869195 wall seconds. Its 40,266 assertions and
3,360 saved-enclosure checks passed. Three separately saved damaged-input
cases were rejected before any model evaluation. The implementation author's
runtime validation is recorded separately from the preceding independent
mathematical review; these are not two independent implementations of the AD
arithmetic. All new verifier costs are separate from the original study and
static-search budgets.

## Independently recheck the saved T7 result

T7 ran once as a local bounded Linux child after the preferred cloud resources
could not be obtained. Read the original archive directly; no extraction,
training, random drawing or native invocation is required for these checks.

The two originally frozen numerical checker sources are archived as `.py.gz`
without changing any executed byte. First materialize the actual v2 source in
the separate temporary directory, using a new target file:

```python
import gzip
from pathlib import Path

review = Path("research/cell_system_review_20261227/t7/local/review")
name = "hepta-cell-222d-t7-saved-results-check-v2.py"
with (Path("TASK_DIR") / name).open("xb") as output:
    output.write(gzip.decompress((review / (name + ".gz")).read_bytes()))
```

```text
python3 -B TASK_DIR/hepta-cell-222d-t7-saved-results-check-v2.py --plan research/cell_system_review_20261227/t7/local/review/hepta-cell-222d-t7-saved-results-verifier-plan-local.json --execution-mode local-bounded --repo REPOSITORY_ABSOLUTE_PATH --artifact research/cell_system_review_20261227/t7/local/t7_local_raw_results.tar.gz --output TASK_DIR/new-T7-numerical-review.json
python3 -B research/cell_system_review_20261227/t7/local/review/hepta-cell-222d-t7-native-field-types.py --artifact research/cell_system_review_20261227/t7/local/t7_local_raw_results.tar.gz --output TASK_DIR/new-T7-integer-types.json
```

Use the actual absolute checkout path and an existing separate temporary
directory. Both output files must be new. A combined pass requires both checks
to succeed and to bind the same original archive SHA256
`c9c9388edc57fe4f103e741309e25ca2347248d08c224566399afde37cb70f2b`.
Do not pass a cloud receipt for this local execution.

The numerical verifier checks 35 frozen source files, the exact 18-member local
archive, saved coefficient construction, all 72 fits, 2,229 candidates, 4,458
native returns, fit-before-assessment barrier identities, all comparisons and
the original actual costs. Its implementation is independent of the study's
fit, generator, evaluator and native modules. Saved jitter metadata is checked;
the random generator is not independently replayed. Resource caps are 180 CPU
seconds, 300 wall seconds and 11,000 unique saved world/parameter evaluations.
The extra integer-type check excludes bool and validates signed-i64 fields,
under separate 5 CPU/10 wall second limits.

The retained actual checks passed 409,008 numerical assertions, 9,300 saved
interval enclosures and 53,496 integer fields. They used 12.269438 and 0.086096
CPU seconds respectively. Full numerical output is stored as
`hepta-cell-222d-t7-results-review.json.gz`; its decoded SHA256 is
`1583a74d4579395802147aa6f5dcbcf84ccfee8e8c9e0bc3bd9593f6764de241`.
The old checker and original cloud-mode plan are retained separately, together
with the pre-result local-mode supplement and unchanged numerical definitions.

The [T7 source README](t7/README.md) documents a distinct new experiment.
Such a run performs additional native calls and must use a new attempt path;
it must never replace the original data or be counted as a saved-data recheck.
