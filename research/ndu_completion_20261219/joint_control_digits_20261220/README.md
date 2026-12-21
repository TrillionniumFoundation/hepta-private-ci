# Joint encoder–generation–control mechanism experiment

Date: 2026-12-20 (America/New_York).

## Results and scope

This fixed experiment trains a shared encoder, a digit-token head, a learned
8×8 image head, refinement cells and a resource/stopping actor. It is a small
two-output mechanism, not a four-modality foundation model.

Joint affine-NDU training improves expected test net utility over the
supervised-plus-actor arm by 0.018399 (three seeds, the same 360 test images).
However, all 12 dynamic policies lose to their own validation-selected static
route. The joint arm loses 0.018267 against its static T route, and its weighted
pixel error is worse than the supervised arm. These negative results are part
of the delivery.

Native HIA selection actually drives 8,628 regenerated trajectories with
17,256 calls and no output/route/MAC mismatch. Every observed greedy route
is T then STOP; native neural execution, speedup and real-route image-refinement
coverage are not established.

## Reading order

1. [REPORT_ZH.md](REPORT_ZH.md): current conclusions, audit, equations, actual results and open blockers.
2. [PROTOCOL.md](PROTOCOL.md): choices frozen before training and test scoring.
3. [FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md](FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md): code-specific cost identity and label-free bound.
4. [repo_audit_notes.md](repo_audit_notes.md): fixed-revision repository facts and prior work.
5. [REPRODUCING.md](REPRODUCING.md): core reconstruction and training instructions.

## Frozen evidence

- [results_summary.json](evidence/results_summary.json), [training_summary.json](evidence/training_summary.json).
- [native_summary.json](evidence/native_summary.json), [adaptivity_bound.json](evidence/adaptivity_bound.json).
- [static_selection.json](evidence/static_selection.json): published in commit 096bc9d2 before test scoring.
- [hepta-ndu-joint-20261220.tar.xz](evidence/hepta-ndu-joint-20261220.tar.xz): source snapshot, all checkpoints, data, outputs, scores, native artifacts and failure logs.
- [DELIVERY_RECEIPT.json](evidence/DELIVERY_RECEIPT.json): the original archive-build receipt; its no-upload field records that build stage, not the later Git publication.
- [CACHE_REBUILD_RECEIPT.json](evidence/CACHE_REBUILD_RECEIPT.json): independent reconstruction status for the 24 omitted terminal-law caches.

The Git archive SHA256 is
`fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b`.
The original ZIP is preserved for local delivery; its SHA256 is
`e94679e38ff2466fda46510e945f8756dac5a7e0fa6f51b9259a9f2f60498872`.
[TRANSPORT_RECEIPT.json](evidence/TRANSPORT_RECEIPT.json) records the lossless
format conversion: all 584 members have identical paths, sizes and SHA256.
The ZIP's base64 request exceeded the MCP 16 MiB limit; the complete tar.xz
fits that limit without omitting or splitting any member.
Core source is fixed at `0ea3651c1c4378c6fdd723f74893cbb988daf163`.
The later report and plotting code describe frozen outputs; they do not change
training, checkpoint selection, cost, score or test choices.

## Figures

![Results](figures/joint_control_results.png)

![Unfiltered actual outputs](figures/actual_outputs.png)

`plot_results.py` reads the archive's saved summary, data and sampled outputs.
Extract the archive into a fresh directory. It contains a top-level
`hepta-ndu-joint-20261220` directory; pass that directory as the bundle:

```bash
python plot_results.py --bundle /absolute/path/to/extracted/hepta-ndu-joint-20261220 --output-dir /absolute/path/to/new-figures
```

The published render used Matplotlib 3.10.8. The figure manifest records
input and output hashes. PDF/SVG metadata may vary with a different rendering
environment; numerical values and sample selection must remain unchanged.
The montage uses the first 12 saved test IDs for seed 1103, with all four arms
and no quality filtering. Three seeds reuse the same images and are not 1,080
independent test tasks.
