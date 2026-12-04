# Q24 Cell-head rows executed as native HIA scalars

## Generation-domain correction (independent follow-up)

The original research compiler admitted generation zero; the pinned Rust `Generation::new` rejects zero. Both original fixtures use generation 7, so their recorded 51 exact scalar returns, seven native traps and 11 preexecution refusals are unchanged. The files included in the original execution manifest remain byte-for-byte intact.

Use [generation-domain-v2/compile_cell_head_hia.py](generation-domain-v2/compile_cell_head_hia.py) for subsequent research. Its only code difference is the generation lower bound 0 to 1. The [follow-up report](generation-domain-v2/RESULT.json) records eight actual checks, including the recomputed-digest zero regression, valid boundaries, exact generated Core/binding identity for both original fixtures, and complete readback of all 51 archived observations. These checks make **zero new native calls** and do not execute the Rust crate. See [the follow-up protocol](generation-domain-v2/PROTOCOL.json) and [reproduction notes](generation-domain-v2/README.md).


## Result and scope

The fixed research protocol completed on 2026-11-30 using the actual direct
HIA machine emitter at Hepta commit
f33d8da316de8fdf27b504371f1a5310997ff548, the revision locked by
Trillionnium-Chain candidate 9f76ac1aa29e9e9cb98a08108c64ec020203782e.

Two HIA programs were admitted, emitted to machine objects, linked with GNU ld,
and invoked in disposable native child processes. All 51 declared scalar
outputs matched the integer reference exactly. All seven negative invocations
terminated with SIGABRT and confirmed process-group completion. All four
compiler controls and seven binding controls refused their substitutions.

These inputs are explicit small fixtures. No model was trained, no digits data
or final test was read, and no runtime slot was acquired or adopted. The
reference is an arbitrary-precision transcription of the pinned Rust
CellHeadV1 arithmetic; this experiment did not execute the original Rust crate.
This is finite evidence for a concrete scalar lowering boundary, not complete
Cell/Circuit integration, training benefit, BP replacement or a universal
backend-refinement proof.

## Concrete implementation

compile_cell_head_hia.py takes bounded Q24 head parameters and an explicit
feature layout. It recomputes the original Rust head digest, emits one HIA
scalar export for each action/value/uncertainty row, and binds the complete
head digest, encoder, generation, Cell ID, layout digest and exact canonical
Core bytes. bound_arguments rederives those bindings and checks the actual
feature words before exposing native scalar arguments.

The research adapter accepts at most three feature coordinates. The executed
fixtures have one and two action rows respectively. Native scalar calling
conventions expose one i64 result per export. A whole-head caller must require
every row to succeed and must retain the original abstention, generation,
input-provenance and action-digest semantics.

This research batch is not a serialized SharedFeatureBatchV1. It does not
authenticate an encoder's execution or source input, produce a CellUpdatePlan,
or become a Circuit runtime owner. Those host boundaries remain open.

The generated program checks each feature range before multiplying, uses
checked signed i64 products and additions, and performs one signed division
by 2^24 after the complete biased sum. Signed division truncates toward zero.
It never substitutes an arithmetic right shift or independently rounded
per-product values. Output range violations and negative uncertainty trap.

For every admitted coordinate and parameter, |x| and |w| are at most
M = 8*2^24. Every intermediate prefix is bounded by

    |bias*2^24| + sum |w_i*x_i| <= M*2^24 + d*M*M.

For the tested d=3 this is 56,294,995,342,131,200, below 2^63-1.
The original Rust implementation's i128 accumulation remains necessary for
its larger supported widths; this experiment does not replace the 4,096-wide
runtime with i64 arithmetic.

At the locked compiler source, the scalar wrapper uses the SysV AMD64 argument
registers first and stack arguments after the first six. Its frame is
align16((n+1)*8), separately bounded by 64 KiB. The tested three-parameter wrapper
has a 32-byte frame. Actual emitted function frames were 384 bytes each, also
below their independent 64 KiB limit. This experiment demonstrates actual
three-parameter invocation; it does not report a 64-parameter execution.

## Frozen cases and observations

PROTOCOL.json was retained before source download or compilation. It fixes
the source revisions, fixtures, 12 primary input vectors, a maximum-magnitude
cancellation vector, seven negative invocations, and eleven rejection controls.

- Primary fixture: 12 vectors times four rows = 48 exact scalar returns.
- Cancellation fixture: three exact rows, including cancellation of positive
  and negative full-bound products without intermediate truncation.
- Seven separate native failures: upper/lower feature bounds, signed i64
  extremes, positive/negative output overflow of the Q24 contract, and negative
  uncertainty. Each case runs alone so a process trap cannot be misattributed
  to another row.
- Eleven pre-execution refusals: stale head identity, invalid parameter range,
  unsupported width, reordered layout, and substitutions of encoder,
  generation, Cell membership, layout digest, feature digest/content, or program.

The full cases, observations, process terminal states, build receipts, source
map, environment and commands are retained. The two executable libraries are
not committed; their exact hashes and sizes are in the build receipts:

| Program | Canonical Core SHA-256 | Native ELF SHA-256 | ELF bytes |
| --- | --- | --- | ---: |
| Primary | cdee3be2f9956d43f9114a3e852dc032a9919b9203d574be6d0cadbb7ec8104a | 044c3ba9caddd981fc33883df34d36acad2b82e447cf7e38b5c107d8ef201b92 | 18024 |
| Cancellation | 6ac56eeda5ae1c880b34e74a2ffbc254d82b5b4158f643277f2d30c5e9006a12 | fb8122dd912322148ec9e3400c9e96b8ef7114852e43608be4d87f711533429d | 13856 |

The recorded compiler implementation hash is
ce622f4e903a9ec410c30d0dd49ff2c32dfc12226b6327c049afe4db60a41a80.
The backend used direct machine emission and GNU ld; no C/Rust/LLVM codegen,
external assembler, self-hosted compiler or silent backend fallback was used.

## Complete measured costs and limits

The program's wall time including sparse source download, compilation,
validation and native children was 10.307616488076746 seconds. Its own CPU
time was 0.259741 seconds; waited-for children consumed 0.896352 seconds.
Peak self RSS was 29,880 KiB. Those are the measured execution scopes, not
end-to-end development or model-authoring costs.

The two build calls took 0.07159943925216794 and 0.04335791664198041 seconds.
Primary native subprocess wall time was 85,209,026 ns and cancellation wall
time was 77,055,313 ns. Their aggregate measured ctypes calls were 33,118 ns
and 12,939 ns. Each case had one repetition and zero warmups; these timings
describe this correctness run and do not establish a speed advantage.
Seven expected trap children each took about 64–72 ms.

Authoring/model/discovery costs remain unknown and incomplete in RESULT.json.
There is no BP comparator and no claim of training speed or net benefit.

## Installed runtime versus the locked source experiment

The actual installed HIA discovery manifest, backend and proof contract were
read first. Subsequent reads of four schemas/examples, plus one isolated
examples retry, timed out. These errors are preserved in LIVE_DISCOVERY.json.
No installed-MCP candidate, compilation, evaluation or adoption ran.

The installed backend hash was
929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe,
which differs from the locked-source experiment above. The installed discovery
described a scalar-only external ABI; the f33 source additionally supports an
explicit borrowed-buffer workload profile. Neither identity substitutes for
the other. The three scalar workload/objective/cost-schema hashes derived from
f33 match the earlier installed discovery artifact hashes; this confirms those
schemas, not equality of the complete installations.

The published independent native-refinement profile covers an unsigned
single-scalar domain. These signed three-input rows are outside that profile.
Passing finite comparisons and typed Core admission do not broaden its proof.

## Reproduction

Python 3.11+, Git, GNU ld and Linux x86-64 are required. No Python dependencies
need installation. Run from the repository root:

    python3 - <<'PY'
    from pathlib import Path
    import shutil, subprocess, sys, tempfile
    source = Path("qualification/hia-cell-q24-20261130")
    output = Path(tempfile.mkdtemp(prefix="hepta-hia-cell-replay-"))
    for name in ("PROTOCOL.json", "compile_cell_head_hia.py", "run_native.py"):
        shutil.copyfile(source / name, output / name)
    subprocess.run([sys.executable, "-B", str(output / "run_native.py")], check=True)
    print(output)
    PY

The driver fetches only the locked commit with a blob-filtered sparse checkout,
checks the clean source identity, refuses mixed installed native-helper
selectors, and retains every command and failure. A fresh run has fresh timing,
host and linker observations. Core identity should remain exact; executable
identity may depend on the recorded linker/build environment. Do not overwrite
the original evidence or reinterpret a failed run as a success.

## Pinned source references

- [Original Rust head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b738c187016371a60165fdf82ca2a57112f5082a/codex-rs/hepta-neuron/src/cell_head.rs)
- [Original shared feature bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b738c187016371a60165fdf82ca2a57112f5082a/codex-rs/hepta-neuron/src/shared_encoder.rs)
- [Chain candidate toolchain lock](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9f76ac1aa29e9e9cb98a08108c64ec020203782e/hia/toolchain.lock.json)
- [Actual HIA direct emitter and scalar ABI](https://github.com/TrillionniumFoundation/Hepta/blob/f33d8da316de8fdf27b504371f1a5310997ff548/hepta/hia_program_native.py)
- [Actual disposable native runner](https://github.com/TrillionniumFoundation/Hepta/blob/f33d8da316de8fdf27b504371f1a5310997ff548/hepta/hia_agent_runner.py)

## Publication

The 28 original lightweight files are preserved byte for byte. MANIFEST.json
records the original execution outputs; README.md and EXECUTION_TRANSPORT.json
were added after execution to explain the result and its readback. The failed
SSH stdout read is retained, followed by successful complete file reads; the
native experiment was not relaunched. No compiled binaries or upstream checkout
are copied into this repository.
