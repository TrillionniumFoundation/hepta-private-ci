# HIA numerical updates in the asynchronous seven-coordinate graph

`qualify_native.py` connects the existing qualified CMOV fixed-gain kernel to the
graph experiment. The original `qualify.py` and `gain_bounds.py` are unchanged.
All updated coordinate values come from the retained HIA-generated shared image;
Python supplies the schedule, history buffers, admissible inputs and quotient
witnesses. There is no Python arithmetic fallback for a native call.

## Exact source and execution scope

The existing evidence is
`research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/`.
`NativeFixedGain` checks the complete bytes of the Core, object, shared image,
independent native evidence, build/evaluation receipts and final review before
loading a private copy of the checked ELF. Their original SHA-256 identities are
listed in `PINS`; mismatch is a hard error. The shared image is 13,728 bytes with
SHA-256 `525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31`.

The existing scalar proof covers this exact image under its stated model,
SysV caller and loader assumptions. This consumer neither reruns nor extends
that proof. It does not change a service profile or adopt a HIA runtime slot.
The TemporalTrace V2 borrowed-buffer refinement requirement is unaffected.

The numerical function is

`ceil(((4+mode)*x + (2-mode)*y)/8) + noise`.

The wrapper admits exact Python integers with `x,y` in `0..2**32-1`, `mode`
in `0..1` and `noise` in `0..2**30-1`. It supplies `qx=x//8` and `qy=y//8`;
the original native kernel independently checks these witnesses. The result
stays in `0..2**32-1`. The public wrapper rejects invalid input before FFI;
the original native invalid-input behavior is process abort, tested only in
isolated child processes with core dumps disabled.

## Reproduction

On Linux x86-64 with Python 3.10 or newer, from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s tools/hcsn/cell_graph_20261229 -p test_native_fixed_gain.py -v
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/cell_graph_20261229/qualify_native.py \
  --output /tmp/hepta-native-graph
```

The output directory must not already exist. The qualifier records source
hashes, complete compressed traces, actual native-call counts, environment and
stage timings. Tests skip this explicitly Linux x86-64 image on other targets;
the public constructor rejects an unsupported platform. No compiler, solver,
download, model, GPU or third-party Python package is needed at execution time.

Reference and native histories evolve independently. Both receive the same
deterministic exogenous mode, activation, delay and noise stream; reference
states are never substituted for native states. Complete event equality checks
every resulting coordinate, including held coordinates. The existing exact
rational checker separately verifies transitions, delays, sliding-window
fairness and the `q=3/4`, disturbance `9`, steady-radius `36` envelope.

The completed qualification used four seeds, delays `0,1,3,9`, and synchronous
and round-robin schedules: **32 graphs, 13,440 transitions and 53,760 returned
HIA calls**, with complete trace equality and all bounds passing. The eight
targeted tests also pass; they include integer boundaries, eight isolated native
abort probes, evidence corruption, delayed histories, corrupted transitions
and a starved schedule despite individually valid native numerical steps.

This closes the numerical consumer gap between the previously isolated scalar
kernel and this synthetic graph. Seven coordinates are not seven trained cell
roles. Scheduling is still Python; learned gains, actual task quality, topology
adaptation, parameter adoption and recursive improver gains are separate work.
The reference-generation and native-graph timings measure different work and
must not be reported as a speedup. Full research/model/discovery cost remains
unknown; reported stage times are nested inside observed end-to-end wall time.
