# Native paired utility adapter

This directory contains the private, retrospective wiring interface between
Chain's original native paired next-use archives and Hepta's exact sequential
utility reader.

The library is `tools/cell_learning/native_pair_utility.py`. It reads original
evidence and computes a diagnostic. It does not dispatch an ELF, train a model,
install a candidate, alter an archive, create a global evidence ledger, or
authorize a reward.

## Frozen owner inputs

The caller supplies all of the following:

1. An explicit immutable `sequential_utility.Contract`, including candidate
   and parent identities, both cost axes, bounds, prices, minimum gain, alpha,
   stakes, population and the maximum unit count.
2. An owner-loaded Chain `dev_native_head_next_use_pair` module and independent
   byte pins for its exact five-file reader closure.
3. An ordered tuple of `ArchiveBinding` objects with the original absolute
   archive locations and independent admission, plan and completion byte pins.

A bare `PAIR_COMPLETION.json` does not qualify. The adapter calls the original
Chain reader's full archive replay, including the retained ELF, source files,
four cold collector identities, native requests and outputs, owned measurements,
completion and frozen input-only plan. Reader bytes are checked against the
caller-supplied pins before and after the prefix. The source pin is checked
before importing the Chain module in the command-line helper.

No threshold, candidate, price, bound, alpha or stake is inferred from an
observed gain. The adapter does not authenticate the external reservation of
these inputs; the registration and source-authentication flags remain false.

## One measured batch is one statistical unit

The only accepted `unit_kind` is `disjoint-batch`. The only cost protocol is
`native-pair-owned-cpu-wall-v1`, with both `owned-cpu` and `owned-wall` axes
in `ns`. The order of the two axes may vary, and names determine their mapping.

Each valid archive contributes exactly one `PairedUnit`. Its parent and
candidate qualities are the original exact equal-component correctness rates.
Its costs are the full measured parent-next-use and selected-next-use batch
CPU and wall values. Costs are not divided by row, alias, component or user
count. Zero, missing, negative, boolean, floating-point and extra cost fields
are refused; values outside the caller's frozen bounds refuse the whole prefix.

The four-arm and paired totals remain in the retained batch-cost JSON. The
statistical comparison uses the two actual next-use arms. Training, caller
preparation, storage, network and GPU costs are not added or inferred. The
result therefore keeps complete-cost, net-usefulness and reward flags false.

The original execution order remains fixed. Wall-time differences may reflect
order and scheduling, and the adapter does not estimate an order-neutral speed
advantage. A batch with zero quality gain can have positive priced utility
under caller-supplied cost weights; that arithmetic result does not establish
complete net useful work.

The candidate must match both the original admission and the actually selected
head. `NoUpdate` runs the parent in the selected-next-use arm. It is explicitly
refused as evidence about a distinct frozen candidate; a measured zero
parent-versus-parent quality difference does not repair the missing candidate
observation.

## Source overlap cannot be hidden by renaming components

Each observation retains the original component JSON, including all task
aliases, outcomes, predictions and action digests. It also retains all declared
cluster, source-event and outcome-receipt identities.

The `PairedUnit.source_components` tuple contains domain-separated exclusion
tokens for **each original identity**, not just a hash of a component's current
membership. If a later batch relabels its component or adds aliases, its shared
event or outcome still collides with the earlier exclusion token. Those tokens
are exclusion keys; they are not additional independent observations.

Any repeated or overlapping source identity across submitted batches refuses
the entire prefix, including an exact duplicate archive. A malformed tail
cannot return an earlier successful diagnostic. Identical feature values with
fully distinct declared provenance remain distinct. Real independence still
requires external authentication and an appropriate sampling process.

The utility reader has a fixed limit of 256 source tokens in one unit. A batch
whose identity closure exceeds that limit is refused. The adapter never
collapses identities or splits measured costs to evade the limit.

## Read-only library API

```python
result = native_pair_utility.read_prefix(
    frozen_contract,
    tuple(archive_bindings),
    reader=owner_loaded_chain_pair_reader,
    reader_pins=independent_five_file_pins,
)
```

`result.observations` preserves the exact quality/cost pairing and raw
provenance. `result.diagnostic` is the deterministic sequential calculation.
A threshold crossing in that calculation is not a claim that the supplied
historical data was prospectively registered, independently sampled, fully
costed or eligible for payment. Those claims remain explicitly false.

The adapter inherits the original reader's absolute-path binding and bounded
non-atomic archive checks. A transported archive is a backup; it must not be
silently relabelled as a new execution at another path.

## Private command-line readback

`read_native_pairs.py` accepts separate contract, reader-pin and binding files,
each with an independent SHA-256 pin. Contract fractions use closed
`{"numerator": n, "denominator": d}` objects. The reader-pin object names exactly:

- `dev_native_head_next_use_pair.py`
- `dev_native_head_evaluation.py`
- `dev_owned_evaluation.py`
- `dev_owned_wait4_timeval.py`
- `w1_owned_process_collector_v1.py`

Each binding contains exactly `root`, `admission_sha256`,
`pair_plan_sha256` and `completion_sha256`. Run the helper with Python's
`-B` flag to keep imported source directories unchanged:

```sh
python3 -B research/cell_federation/native_pair_utility/read_native_pairs.py \
  --contract /private/frozen-contract.json \
  --contract-sha256 "$CONTRACT_SHA256" \
  --reader-pins /private/reader-pins.json \
  --reader-pins-sha256 "$READER_PINS_SHA256" \
  --bindings /private/ordered-bindings.json \
  --bindings-sha256 "$BINDINGS_SHA256" \
  --reader-directory /private/frozen-chain/scripts \
  --private-output /private/new-wiring-readback.json
```

The helper writes one create-only private output outside its source checkout.
A refused prefix exits nonzero and writes no partial diagnostic. All outputs
are labelled `retrospective-deterministic-wiring-only`. The helper has no
automatic retry, model execution or publication path.

## Validation and evidence boundaries

`test_native_pair_utility.py` contains deterministic synthetic adapter controls.
They test whole-batch costs, aliases, source overlap, changed candidates,
NoUpdate, source and completion pins, missing measurements, contract bounds,
incomplete-cost claims and complete-prefix refusal. They are not native model
execution evidence.

Actual validation separately replays the four retained Linux cases through the
original pinned Chain reader: a positive next-use difference, a NoUpdate, a
later regression and a balanced two-component batch with 31 aliases. The
NoUpdate is expected to refuse candidate adaptation, and combining cases that
reuse original source identities must refuse. These already observed cases
validate wiring only; none is retrospectively promoted to a registered trial.

Raw archives, task features, receipts and process records stay in private
evidence storage. This directory contains source and interpretation rules, not
a public projection of raw evidence.
