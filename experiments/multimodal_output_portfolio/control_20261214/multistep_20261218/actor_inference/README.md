# Single-state inference for six frozen synthetic actors

This directory deploys the six already trained 581-parameter policies as an independently callable actor. It performs one state parse, one 18-dimensional feature construction, and one tanh/softmax MLP. It does not build transitions, evaluate a Bellman table, retrain parameters, or generate media.

The caller must choose a model explicitly. `INDEX.json` lists all six methods/seeds and artifact hashes. Each selected parameter vector is checked against a pinned SHA256 from the original completed `RESULTS.json`; the original full result is not needed at inference time. Copy this directory with Python 3 and NumPy installed to use it independently.

## Interface

```python
from actor import Actor

actor = Actor("exact_risk_adjoint_seed11")  # Explicit example, no best-seed selection.
result = actor.infer({
    "context": [0.7] * 4 + [0.125] * 4 + [0.055] * 4,
    "quality_bits": 0, "remaining_steps": 4, "budget": 5,
})
```

Or run `python3 actor.py --model exact_risk_adjoint_seed11` and supply one JSON state per stdin line. The output contains the five action probabilities, first-max greedy action, model identity, and whether emission is forced. Invalid requests return an error in the CLI; the Python API raises an exception.

The context contains known synthetic success probabilities, interference probabilities and prices in the original declared ranges. It is not a learned raw-media encoder. Bits are ordered text/audio/image/video from least significant to most significant. A quality bit of zero does not mean a missing modality. `remaining_steps=h` is in 0..4 and the exact remaining budget must be `h+1`. At h=0 all fields are validated and emit has probability one. The interface supports this fixed unit-cost budget relationship only.

## Reproduction and evidence

The frozen `PROTOCOL.json` defines the finite equivalence test and the scope of timing. Run from this directory with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 verify.py`. It compares 6 × 128 × 4 × 16 = 49,152 probability vectors and greedy actions against the original `learned_control.forward`, plus 12,288 forced-emission states and malformed-input/artifact checks. No policy-quality or training evaluation is performed.

`export.py` mechanically regenerates all artifacts and the index from the pinned completed result; it does not inspect policy scores or select a seed. It refuses to overwrite different retained artifacts. Verification also retains failures and refuses to replace an existing receipt. For a new reproduction, preserve any existing `VERIFICATION.json` under a new name before running; timing-dependent receipts need not be byte-identical.

`VERIFICATION.json`, when present, records actual measured errors, every model, input checks, source/artifact identities, runtime and descriptive loaded-actor CPU/wall timing. No speedup claim follows from a timing result without a complete comparable baseline. The frozen training study and its limitations remain in the parent directory.
