# Official WeightCode SCAN reproduction

Executed 2026-12-05 America/New_York (2026-12-06 00:29 UTC).

Source: https://github.com/Gen-Verse/WeightCode at 297c24db4b63c09a78d3552ac5f90865eaf95c9a. Source checkout was unmodified.

## Observed result

- New held-out commands: 0/2568 to 2563/2568 (99.80529595015575%).
- Old held-out commands: 996/1000 to 996/1000, zero previously correct examples broken.
- Changed parameters: 257 of 803975.
- Child tensor identity: 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0, exactly matches the published parameter-set hash. This hash covers tensor names, shapes, dtypes and bytes, not NPZ archive metadata.
- Official replay and full evaluation: 138.29679124199902 seconds; prior download: 73.48433813700103 seconds.
- One BLAS/OMP thread in both parent and isolated-environment child. No GPU, no paid API, no language-model call. Parent max RSS 539804 KiB; child max RSS 484536 KiB. These are separate process maxima, not the maximum concurrent sum.
- Independent fresh Python process reconstructed the child from the saved base and derived patch, serialized it, reloaded it, and verified the canonical tensor identity and 257 changed parameters in 0.08736204099841416 seconds.

## Reproduce

Clone the pinned source and use Python 3.12 with NumPy 2.3.5. The official command is `python -m weightcode --threads 1 reproduce scan`; note that the pinned CLI hardcodes four threads for its child runner despite this flag. Our recorded `driver.py` calls the official `scan.run()` with `UnisolatedRunner(threads=1)` instead, and bounds program execution to 180 seconds and the full shell command to 300 seconds. Change the explicit checkout/output paths in `driver.py` when moving the experiment. The driver itself and all observed logs are retained here.

The published program and NumPy forward implementation were read before execution. All model, program, session and SCAN text inputs were pinned by published SHA256 before use. Full input identities are in reproduction_manifest.json; original large arrays remain in the external checkout/output directory and are not copied into the Hepta repository.

This is a replay of an already discovered program, not a new LLM discovery session. It does not measure original editor inference, diagnosis or candidate-search cost; it does not establish no-BP foundation-model training, Hepta transfer, or a speedup over a freshly measured training baseline.
