# Reproduction and delivery boundaries

The reusable runtime implementation is `provider.py`, `runtime.py`, `native_loader.py`, `hia_worker.py`, `export_heads.py`, and `harness/`. The preparation/qualification scripts are research runners with explicit pinned paths for this workspace. Keep the 17 files in the original `tools/hcsn/stem_cell_20261229` frozen.

## Local full-chain run

Use the real Rust toolchain and actual source adapters in Cargo.toml. The Cargo.lock retains real, already cached serde 1.0.229 and serde_json 1.0.157 with float_roundtrip. No dependency stubs are valid substitutes.

```bash
CARGO_HOME=/home/agent/hcsn_85cbbb4d4f72_build/stateful-owner/cargo-home \
CARGO_TARGET_DIR=/home/agent/hcsn_85cbbb4d4f72_continuation/growth_runtime_build \
PATH=/tmp/pocket4-android-ef443e5a84e0/native_frontend_work/validation-tools/rust/bin:$PATH \
cargo build --locked --offline -p hcsn-growth-runtime-probe
OPENBLAS_NUM_THREADS=1 python -B prepare.py /absolute/new/output
OPENBLAS_NUM_THREADS=1 python -B phase.py /absolute/new/output 0
```

Launch phase 1 in a fresh process and pass the independently retained SHA256 of PHASE_0.json as its fourth argument. Then run `verify.py`, `migration_checks.py`, `export_runtime_fixtures.py` against the new output. Every output directory must be fresh; immutable objects and HIA log directories reject reuse. Actual owner events, uninterrupted references, reset counterfactuals and migration events have separate counters.

The current `make_kernel_fixtures.py` at the working root is deliberately retained as the failed development source because it was included in the original source snapshot. **Do not use it as a qualification source.** Use `make_kernel_fixtures_v2.py` and evidence/HIA_KERNEL_FIXTURES_V2.json, which use floor for renewal coefficients. The final integrated tools should place the old generator under a development-evidence directory, retaining its bound bytes there.

## GPU

Extract GPU_INPUT_BUNDLE_V2.zip to a new directory on a working CUDA/ROCm installation and run:

```bash
python -B gpu_growth_qualify.py /absolute/new/extracted/gpu
```

The bundle contains the exact original frozen GPU forward implementation, actual saved growth weights, fresh CPU references and a complete SHA-bound input manifest. The GPU must be available; absence produces failure. The runner does no optimizer or backward work and requires inference_mode plus immutable weights. The budgets and binary64 metadata predicates are fixed before execution.

The qualified Pocket4 interpreter was the original job's actual executable:

`/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python`

The first uploaded GPU bundle was prepared before adding the nine extra tensor inspections to the reported guard count. The execution job applied the exact SHA-pinned one-line reporting correction and verified the final script/manifest digests before inference. GPU_INPUT_BUNDLE_V2.zip contains exactly the qualified source and manifest.

## Isolated desktop

Extract DESKTOP_INPUT_BUNDLE_V2.zip into a fresh directory on an x86-64 Linux host with NumPy, Tk, Xvfb and xdotool. Run:

```bash
xvfb-run --auto-servernum --server-args='-screen 0 800x600x24 -nolisten tcp' \
  python3 -B desktop_monotonic.py --root /absolute/new/extracted/desktop
```

The independent Tk process is launched with /usr/bin/python3. It records readiness and explicit observation acknowledgments using the same host monotonic clock. The controller waits for real observation aging, uses the declared short budget, receives an explicit new budget, observes the form, and executes only the exact owned test window's actions. It does not access existing user windows, personal apps, or network services.

The five-second value is a declared host execution contract with timeouts and measured completion, not a learned duration estimate. Three raw timestamp derivations and 132 actual integer outputs can be independently checked using verify_desktop.py after restoring the execution files beside the unchanged model weights.

## Public export

`export_public.py` only copies selected named code/artifact files and objects reached from saved successful receipts. It rejects private/owner/target/cache paths. PUBLIC_FILES.json is the sole packaging allowlist; the ZIP is built only from it. Do not recursively zip this working directory, the original stateful_owner_probe, or any constructed artifact owner.

The local Rust source adapters and build target are environment-specific. They identify actual pinned source files; this research package does not imply production model adoption, lifecycle cutover, a complete fault-recovery matrix or Agentd deployment.
