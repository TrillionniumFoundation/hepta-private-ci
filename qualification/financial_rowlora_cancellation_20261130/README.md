# RowLoRA factor cancellation: exact manufactured counterexample

This directory preserves the original seven source, proof and result files from one completed offline qualification. It shows that an exactly zero materialized effective-weight change does not, by itself, imply an unchanged two-linear floating forward.

The scalar contract is binary32 round-to-nearest, ties-to-even after every multiplication/addition, with finite values and gradual underflow. The construction has real and materialized binary32 BA equal to zero, while the two-linear path has an increment of -1024. A positive frozen base norm avoids confusing this claim with the original norm function's zero-denominator rejection.

## Files and reproduction

- `exact_counterexample.py`: Fraction arithmetic, exact binary32 encoding and six rounding boundary controls. It uses a Linux/Unix CPU limit; it does not import Torch or load a model.
- `RESULT.json` and `OUTER_RECEIPT.json`: unchanged original completed mathematical qualification and owner cost receipt.
- `source_binding.py`: parses a separately supplied original source file without importing it; verifies its SHA, selected profile and forward/materialization AST.
- `SOURCE_BINDING.json` and `SOURCE_BINDING_OWNER.json`: unchanged original static source attachment and positive-base extension.
- `PROOF.md`: exact construction, arithmetic derivation and applicability limits.

To recompute the public mathematical example on a supported Python/Unix host:

```sh
python3 exact_counterexample.py result.new.json
```

The new timing fields and output-file hash will differ from the retained receipt. The source-binding program requires the separately supplied private original model source and the retained `RESULT.json`; its full-source preimage is intentionally not included. It verifies source structure, not a loaded checkpoint's runtime behavior.

## What follows

The measured materialized norm can be arithmetically correct while omitting an intermediate rounding path. A complete verifier needs the stored factors, a specified forward arithmetic contract and an appropriate path/error bound or actual forward evidence. The supplementary bound in `PROOF.md` assumes its declared dot implementation and excludes overflow/underflow.

This example establishes neither an actual checkpoint edit nor a GPU-specific defect. Its large manufactured factors are not evidence that a more restrictive native factor-admission domain accepts them. It does not claim that these inputs are reachable under the original model. No model quality improvement, general model impossibility, production adoption, training, or new accelerator evaluation is reported.

## Original evidence

The mathematical result is 3015 bytes, SHA256 `27c82f9a600853dceaa0b33e5116399aa170fd0ec142969831a143668e3b633d`.
The independently inspected original model source is 11087 bytes, SHA256 `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`.
The retained owner reports 0.080156694 CPU seconds and 0.082616340 wall seconds. Those are historical costs, not a new replay performed by this publication.
