# Historical full-phase experiment recovery

Recovered read-only on 2026-12-04 (America/New_York) from the current Mac HeptaRuntime controller and ROG. This recovery did not execute, resubmit, resume, or adopt any historical cloud task. The original router database was opened with SQLite `mode=ro` and only the exact matching HCSN rows were read.

## Result

The eight-arm full-phase experiment advertised as being prepared in PR #7809 has real staged source and two failed cloud attempts. Neither attempt produced a trained comparison. Both failed before the first update because CUDA was unavailable. A subsequent separate device-only diagnostic confirms a CPU-only execution environment for its own sunfo request. The reason that a T4-requested task received that environment is not identified by these receipts; they do not distinguish request serialization, account eligibility, or platform provisioning causes.

| Original task | Account | Router state | Provider state | Scientific result |
| --- | --- | --- | --- | --- |
| hcsn-fullphase-65003-20261201-v1 | sunfo | COLLECTED | ERROR | CUDA unavailable; no result.json or predictions.npz |
| hcsn-fullphase-65017-20261201-v1 | tomas | COLLECTED | ERROR | CUDA unavailable; no result.json or predictions.npz |
| hcsn-fullphase-device-sunfo-20261201-v1 | sunfo | COLLECTED | COMPLETE | GPU_UNAVAILABLE; zero training updates |

The first two router intents explicitly requested T4 and 600 seconds. Their retained stdout traces both end with `RuntimeError: CUDA requested but unavailable; no CPU fallback`. The device diagnostic requested T4 and 120 seconds, and reports PyTorch 2.11.0+cpu, compiled CUDA null, CUDA unavailable, device count zero, no NVIDIA device nodes, and no nvidia-smi executable. It loaded no dataset. Its provider COMPLETE state is therefore not GPU success.

A source directory for seed 65029 exists at `/home/qian-qi/HeptaRuntimeTasks/hcsn-fullphase-65029-20261201-v1`, but no matching request row was returned from this current router database. This limited observation does not prove that no execution exists under another controller or identifier. It is not reported as a completed or failed run.

## Retained evidence

- `fullphase_historical_task_metadata.json`: exact original task/provider IDs, source identities, requested accelerator, original outcomes, output paths, artifact and log hashes.
- `fullphase_history_0.log`: complete collected stdout for seed 65003; SHA256 `0ee3c61e64108e55c0b0aeb45f92bc45ead535b472445e1d6dbf997eaa031c46`.
- `fullphase_history_1.log`: complete collected stdout for seed 65017; SHA256 `ee3280662790ed8a3e881a5e2a8f5095df1e56ca164384369a6c52a9a2cf4261`.
- `fullphase_history_2.json`: complete device-only diagnostic; SHA256 `d2e0810dbf19e1309c0e621599a43a23974831a60fbe5a228428cbc9416eb854`.
- `fullphase_source_receipt.json`: descriptor/version-bound source transfer metadata and seven chunk hashes for the seed-65003 source. Full source size 452624 bytes; SHA256 `8842d2a7864199d5f37dd19da57cd12b7a32815d5eca6c3dbaf14d0b30de1f18`. The locally recovered full source was independently verified against the router intent and source file; it was statically decoded without execution.

All three downloaded log/diagnostic byte strings were SHA256-checked against the original collected-output metadata. No account credentials or authentication payloads were copied.

## Source recovered without execution

The full-phase source packages three modules whose original hashes were independently checked: operators `8c5e07782716837038598b03a749b9a6e254f4304e5853b77c5a6e041ba67f73`, preflight `3c745c9e8ba26217b368598988408cf99366ea434fe39a4683a7429fe9bfc13d`, experiment `ef19004d815599c218a5b999a22a9e9e533fdf2d10e49af20bb7bc1ec1fde77f`.

The eight arms are plain_exact, plain_RK4, additive_native_RK4, price_conjugate_exact, plain_exact_short, plain_exact_even, tanh_tied_bias, and tanh_full_bias. Each planned seed used 128 Adam updates, batch size 192, and the historical PenDigits development split. Most arms have 2194 parameters; tanh_full_bias has 2230. All train through BP. The preflight budget gate must pass before training; actual CUDA availability is checked even earlier. The protocol hash is `8fcfd3eb6f2a2ffaa0f8a4d40f879e21c6d0c0ec75614069669dc76f1649e584`.

These failures supplement the existing six-arm, 18-run negative results. They neither supersede those results nor provide an eight-arm accuracy result. The new reset-mixture identification study is a separate task and must preserve its own source, provider request, actual device verification, and result lineage.

