# Directly authored phase-type belief cell

This experimental specialization stores one F32 rate and symmetric F32 emission
weights for a known four-phase cyclic process. It maintains four continuous
posterior probabilities and physical time. Its three-sensor artifact has 25 F32
elements, including symmetric repetitions. Parameters are constructed from an
explicit specification; no optimizer, backpropagation, fitting or GPU is used.

For architecture and all task scores, see the
[research report](../../../research/hcsn/20270101_phase_type_stem/README_ZH.md).
For derivation and supported input contracts, see [THEORY_ZH.md](THEORY_ZH.md).

## Model use

```python
from tools.hcsn.phase_type_stem_20270101.model import Model

model = Model.authored(1.0, {"coarse": 0.62, "medium": 0.78, "precise": 0.93})
state = model.initial()
state, evidence = model.observe(state, 1, "medium", 0.4)
prediction = model.forecast(state, 0.0, delay=0.3)
artifact = model.dumps()
checkpoint = model.checkpoint(state)
restored_model = Model.loads(artifact)
restored_state = restored_model.restore(checkpoint)
```

`observe_many` fuses simultaneous sensors under the explicitly declared
conditional-independence assumption. `forecast` is read-only. Same-genome
instances can start from the same immutable checkpoint and then evolve
independently. `edit` returns a new immutable parameter artifact; a substantive
F32 weight change rejects the old state and needs externally supplied history
replay or a new genesis. A no-op edit is not a learning improvement.

The source identity is not an environment or production-owner identity. This
module does not register a production `CellKernelV1`, act on devices, implement
general perception or generate autonomous edit proposals.

## Reproduce the recorded numerical profile

The recorded local environment is Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0,
Linux x86-64. Exact source and environment identities are in each run's
`PROTOCOL.json`. Run commands from the repository root and use a fresh output
directory. Existing outputs are deliberately never overwritten.

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -m unittest tools.hcsn.phase_type_stem_20270101.test_model -v
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -m tools.hcsn.phase_type_stem_20270101.qualify --output /tmp/phase_python_confirmation --episodes 2000 --seed-offset 1000
```

The initial protocol is [BENCHMARK_PROTOCOL.md](BENCHMARK_PROTOCOL.md).
The boundary repair and new seeds are recorded in
[CONFIRMATION_PROTOCOL_V2.md](CONFIRMATION_PROTOCOL_V2.md).
The independent oracle builds its own generator and uses SciPy `expm`; it does
not import the candidate's transition formula.

The frozen scorer clips probabilities to `[1e-12, 1-1e-12]` before computing
natural-log loss. Descriptive paired 95% intervals use the mean per-episode loss
difference plus or minus `1.96 * SE`, where `SE` is its sample standard deviation
divided by the square root of the episode count. They are normal approximations
without simultaneous multiple-comparison correction.

`episodes.jsonl` contains per-episode outputs and input summaries: input hash,
observation count, remaining time, delay, target and predicted probabilities.
It does not contain the full observation sequence or hidden-phase path; inputs
can be regenerated with the frozen generator, seeds and environment.

## HIA numerical execution

Use an isolated Hepta checkout at commit
`809f3523b585a33f2229db941de052cce9b35be8`. The build verifies the pinned compiler
implementation and binary64 reference source. Linux x86-64, the ordinary C scalar
ABI and an available host linker are required.

```python
from tools.hcsn.phase_type_stem_20270101.native import compile_kernel, NativePhaseStep
from tools.hcsn.phase_type_stem_20270101.qualify import run

compile_kernel("/absolute/path/to/pinned/Hepta", "/tmp/phase_hia_fresh_build")
native = NativePhaseStep("/tmp/phase_hia_fresh_build")
run("/tmp/phase_hia_fresh_confirmation", 2000, native, seed_offset=1000)
```

HIA emits native integer instructions for binary64 scalar arithmetic. Python
validates and traverses arrays, transports bits, and supplies transition and
emission coefficients. HIA participates in observation updates; final delayed
forecasts still use Python/NumPy `Model.forecast`. Complete-model native
execution, ARM64/NPU support and production adoption are separate tasks.

The native numerical controls can be replayed with:

```bash
python -m tools.hcsn.phase_type_stem_20270101.native_controls --source-root . --build /tmp/phase_hia_fresh_build --output /tmp/phase_native_controls.json
```

Keep all methods and interventions when comparing results. A positive result in
this known synthetic process does not establish open-world dynamics, semantics,
device-control capability or autonomous RSI.
