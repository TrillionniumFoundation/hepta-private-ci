# Frozen v2 prospective challenge — FAIL retained

This appendix records one prospective draw after v2 and the evaluator were frozen: one IID and one OOD world, three actual native reader requests, two declared evaluation laws, and a scientific **FAIL**. It does not replace the earlier two-exposed-world qualification in `../wsp_ndu_two_law_20261204`.

Read `REPORT.zh.md`, `MINIMAL_COUNTEREXAMPLES.json`, and `GATE_DECISION.json` first. The evidence-consistency review passed; the learning/qualification gate failed. No fitting, candidate changes, extra native requests, or new entropy draws followed the failure. No production adoption, owner-signed rollback, or successful fallback is claimed.

## Archive and reproducibility boundary

- Original frozen plan/source, seed/generation records, 16 synthetic cohort files, three actual public native responses, original START/READ/STATUS tool returns, complete evaluation details, and independent reviews are retained. Source absolute paths are historical originals and are intentionally unchanged.
- `ARCHIVE_INDEX.json` describes lossless compression. `evaluation/RESULT.json.xz` reconstructs the exact 1,544,375-byte result. Concatenating the two `KNOWN_SCHEDULE13_UNION.json.xz.part*` files in listed order and decompressing reconstructs the exact historical hash list. Every repository blob is at most 500 KiB.
- `MANIFEST.json` pins every public payload, including the post-result archive verifier. Four full checkpoints, the private native stdin containing them, and private hidden-feature/constraint inputs are not published. `OWNER_INPUTS.json` lists omitted object hashes and reasons. The omitted `native/TRANSFER.json` is redundant public-response transport, not a missing scientific output.
- The new synthetic `generated/*/evaluator.json` contains the generator's realized latent labels, and `boundary_*.json` its synthetic packets. They are retained for generation provenance. The native policy evaluation uses the public schedule and the two declared probability laws, not those realized latent labels as policy inputs. They contain no model hidden vectors or real user data.
- `native/START_TOOL_RECEIPT.json` embeds only the frozen runner source in its bootstrap. It does not include private stdin. `READ_TOOL_RECEIPT.json` embeds the public execution receipt. These are actual unmodified tool returns, not a newly invented launch receipt.

Run the read-only archive check from any working directory:

```sh
python /absolute/path/to/wsp_ndu_prospective_20261204/verify_archive.py
```

It validates manifest/decompression/source pins, the retained freeze/seed/generation chain, public native response identities, all 3,624 raw score argmax decisions, and the signs/counts of retained exact rational intervals. It **does not rerun the DP**, model inference, world generation, or solver. It **does not authenticate omitted model bytes or prove hardware execution**. `-O` / `PYTHONOPTIMIZE` is rejected. The checker writes nothing and does not redraw entropy. Its `PASS` means archive consistency, while its separate `scientific_verdict` remains `FAIL`.

The frozen numerical evaluator is preserved as `evaluate.py`. Its full `main` calls `common.plan`, which requires all four omitted checkpoint bytes. An authorized owner can make an isolated copy, reconstruct archived originals, supply the four exact private files listed in `OWNER_INPUTS.json`, and run the original evaluator with retained responses into a fresh output directory. Do not run `generate.py` or the remote/native launcher to claim replay of this once-only challenge. The existing `evaluation/` must be preserved outside that isolated replay output, because the original evaluator creates it exclusively. A public reader can also inspect `evaluate_world` and the two frozen mathematical modules; no fresh public DP run is claimed for this packaging step.

## Scope

The new worlds were drawn after the v2/source freeze and did not collide with 17,076 known historical schedule hashes. The 512 missing historical schedules prevent a claim of complete historical novelty. Two new worlds provide counterexamples; they do not estimate a population generalization rate or cover new decoders/tasks/users. The CTMC evaluation law uses the retained historical tables and TRAIN-fitted decoder with exact row normalization, not a new empirical population truth sample.

The strict local losses occur on legal counterfactual paths, outside the four policies' own root-visited supports. Each world/law has two failing zero-cost states and seven failing cost contexts relative to joint. All four v2−joint root differences are exactly zero. Joint and v2 already have strictly negative root differences against B49 on these worlds. OOD additionally has two improved states / nine improved cost contexts relative to joint; those improvements are preserved.

Recorded new-stage CPU is 4.647540 s, or 9.004510 s including the old-fixture preseed check, under the declared 55 CPU-second sum of process caps. These figures exclude engineering, transport, packaging and tool service CPU, and parents are sampled before their final receipts. They are not end-to-end energy or server CPU measurements. Native cgroup limits were requested; actual cgroup property readback was not exposed. See `RESOURCE_ACCOUNTING.json` and `reviews/final-review.md`.
