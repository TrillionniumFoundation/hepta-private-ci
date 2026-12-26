# Independent raw-input separation replay

The original mathematical run is complete. Its RESULT.json and both the rejected invocation record and corrected invocation protocol are retained. The first process was rejected before reading any input or creating its output directory because the root supplied the wrong protocol hash. There was exactly one completed arithmetic reconstruction and no model or solver execution.

The six files under original_inputs are the original pinned inputs. To replay on another host, copy RAW2288_INDEPENDENT_REPLAY_PROTOCOL.json to a new file, rebind each inputs[role].path to the extracted original_inputs/role file with its existing extension, and choose a new absent output_directory. Preserve the worker_sha256 and every input bytes/sha256. Record the re-bound protocol as a new replay protocol, calculate its SHA-256, and pass that exact digest as the final argument:

```
python -I -S verify2288_from_raw_inputs.py /absolute/path/rebound_protocol.json ACTUAL_REBOUND_PROTOCOL_SHA256
```

The script requires Linux CPU affinity 0 and Python standard-library binary64/Fraction support. If this CPU is unavailable, record a distinct execution envelope before adapting the affinity; do not claim original platform identity. The exact arithmetic is independent of NumPy, SciPy, a solver, or the LP compiler. The inherited gamma100 qualification of the original saved Actor remains an explicit assumption. The script verifies 2,288 saved-score first-argmax choices, all comparison identities, 1,822 fixed comparisons, 99 supported RHS values rebuilt directly from original NPZ/F32 inputs, and a strict rational polynomial separation inequality.

The replay does not compute a new network output, generate weights, or broaden the conclusion to a changed first layer, changed B channel, different action labels, or unrestricted NDU optimization. The 30-second signal alarm covers the arithmetic and input rehash stage; initial/final file writes are outside that alarm. Total elapsed time and CPU use are reported.
