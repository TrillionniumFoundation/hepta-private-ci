# Verify the two study trees together

Keep both research branches locally, with their Git indexes and matching
versions of the study files. The [first study](../REPRODUCE.md) retains its
own fixed inventory of 243 paths. This check keeps that inventory in place,
includes later Hepta study files and selected Chain characterization tests,
and checks the shared source exclusions. It does not attest every file on
every upstream branch. No invocation executes a downloaded helper or
fetches an asset automatically.

## Material checks

From research/cell_utility, run the commands below. CHAIN points to the
Trillionnium-Chain repository root. Use Python 3.12 and single-threaded BLAS.

~~~bash
python3 -B -m recheck.verify "$CHAIN"
python3 -B -m recheck.verify "$CHAIN" --inventory-only > "$work/observed.json"
diff -u recheck/materials.json "$work/observed.json"
~~~

The build inventory uses paths tracked in the Git index and hashes current
regular file contents. Include staged changes for a review of an intended
commit. The new inventory excludes itself, and the older inventory is
reproduced from its original scope. Selected Chain paths are files prefixed
with public_, capacity_v3, test_public_, test_capacity_v3 or research_round3
in qualification/trajectory-useful-learning, case insensitive. Both study
workflows are included. Relative inline Markdown links are checked against
known tracked paths, without fetching external links or validating anchors.
A mismatch should be investigated against a pinned Git tree. The checker
does not overwrite the recorded material.

## Full local test suite

Run the original release build in an isolated Cargo target directory as in
[the build instructions](../REPRODUCE.md). Preserve the supplied release
directory and its matching deps through the build. Cargo can embed the
path spelling of the crate cache in the ELF. In this study, canonicalizing
a path containing a parent step changed the executable digest even with
the same lock and compiler. Do not reuse a measured executable identity
on a different build. The [independent rebuild](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/47d90f13cd20ab550f562520232079d286c26674/qualification/trajectory-useful-learning/public_budget_rebuild.md)
is a separate record.

| Variable | Required value |
| --- | --- |
| CELL_BIN | Release directory containing the four native binaries and their build dependencies |
| TRNM_CHECKPOINT_BIN | Absolute path to the original executable built by cargo build --locked -p trnm-checkpoint-store under trillionnium in the Chain checkout |
| MINI_TREE | [Local τ² Git checkout](https://github.com/sierra-research/tau2-bench/tree/9daa383b5fe51615248e320759c86a9e100ba5fa) with the three Mini Git objects |
| TAU | Absolute path to its data/tau2/results/final folder with the six pinned source archives |
| AGENTS_SDK_TREE | [Pinned SDK checkout](https://github.com/openai/openai-agents-python/tree/v0.28.0) for layout checks |

Run bash recheck/check.sh from the Hepta study folder, or add --already-built
to use existing binaries for the adapter, lifecycle, catalogue and adaptive tests.
Additional optional checks rebuild the exposure inventories when the
corresponding paths are supplied. Set TARGET and BITEXT together for the
[telecom](../transfer_domain/README.md) and [service](../language/sparse/README.md)
materials, SLURP_TREE for the [intent corpus](../gradient_free/hidden_transfer/README.md),
and SGD_TREE for the [service dialogue repository](../transfer_domain/dialogue/README.md).
The initial catalogue takes a subset of input identities from the registered
manifests. It does not reread every original corpus. The dialogue inventory
re-derives each dialogue range and archive digest directly. The three splits
cover 22,825 split-qualified dialogues, 181 associated archives and two
service schemas. The [development check](methods.py) uses the frozen
reading of train and dev service catalogues. Five exclusion manifests
must match across both repositories.

These are unit and integration tests, including some expensive full process
reconstructions. Follow each study's own commands for independent training
or hardware timing runs. The [SDK tests](../host/adapter/LIVE.md) additionally
require the installed pinned SDK and explicit opt-in. A source checkout
alone does not run them. Native socket tests need a host with local socket
binding. A refusal must remain visible as a failed test. The isolated
probe experiments are separate from those integration tests.
