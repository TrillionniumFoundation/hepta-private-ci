# Agent harness (reference implementation)

The server side of the seven MCP tools through which the weight-programming agent acts, the sandboxed CPU kernel
it programs in, the local MCP server, and the editor brief it received. This is the code that ran the paper's
sessions, cleaned of deployment-specific paths. It is a **reference implementation**: it needs a Linux host with
root (namespaces, chroot, seccomp), and the `rollout` / `probe` back ends need the pi0.5 + LIBERO stack
(`wsp_eval`, `wsp_policy`; `scripts/setup/install_env.sh`). See "What is not included" below.

```
harness/
  prompts/editor_p2/     TASK.md, TOOLS.md, RULES.md: the brief given to the agent (verbatim; SHA256SUMS)
  client/wsp_mcp.py      MCP server (stdio, standard library only) run next to the agent; forwards every tool
                         call as one JSON envelope over ssh to the gateway
  scripts/wsp_gate       the fixed gateway command (ssh <gate host> <checkout>/harness/scripts/wsp_gate)
  scripts/new_session.py create a session dir $WSP_DATA_ROOT/sess/<run>/ (config, budgets, pool)
  scripts/build_kernel_inputs.py   the kernel's read-only inputs (base weights of the adapted modules, S,
                         second moments of the three roles, practice pool and baselines)
  scripts/build_pool.py  practice pool and stored base / S outcomes
  scripts/kernel_sandbox.sh, kernel_supervisor.py, canary.py   default-deny sandbox (no network, no GPU,
                         uid 65534, seccomp), its supervisor, and the isolation self-test run before every kernel
  wsp_harness/
    gateway.py           one tool call per process: schema, segment, pool and budget checks, charging, ledger
    session.py           session state, single-flight lock, the one authoritative edit check (EditVerifier)
    schemas.py           request schemas and budgets of the seven tools
    kernel.py, kernel_client.py, kernel_prelude.py   the persistent Python kernel (kernel_exec), its client, and
                         the prelude (MODULES, S_LORA_A/B, ACTS, write_adapter, ...); submit re-runs the program
                         in a fresh sandbox and compares the adapter's sha256
    services.py          job protocol between the gateway and the eval workers (rollout, probe); FakeClient
    worker.py            resident evaluation worker (hot-swaps an edit into the policy and runs practice episodes)
    probe_service.py     teacher-forced flow-matching probe of an edit
    paths.py             deployment paths from environment variables
```

Tools: `kernel_exec`, `probe`, `rollout`, `notes_append`, `notes_read`, `budget`, `submit` (see
`prompts/editor_p2/TOOLS.md`). Budgets used in the paper: 200 practice episodes, 15 probes, 150 kernel runs,
120 tool calls, 4 hours.

## Configuration

| Variable | Meaning |
|---|---|
| `WSP_DATA_ROOT` | root of sessions (`sess/<run>/`), kernel inputs, probe caches (default `~/wsp_data`) |
| `WSP_BASE_POLICY`, `WSP_S_ADAPTER` | base policy checkpoint dir and the gradient LoRA S |
| `WSP_S_SHA256` | sha256 of S's `adapter_model.safetensors` (or `services.s_sha256` in the session config) |
| `WSP_PRACTICE_EPISODES_SHA256` | expected `episodes_sha256` of the practice plan |
| `WSP_KERNEL_VENV` | venv with numpy, scipy, safetensors only (no torch) for the sandboxed kernel |
| `WSP_BASELINE_OUTPUTS` | outputs of the practice baseline run that sessions are set up from: practice plan, baseline records of the base policy and S, S's probe records (default `$WSP_DATA_ROOT/outputs/baseline`) |
| `WSP_HOTSWAP_CHECK` | path of a hot-swap check module for the real eval workers (not included, see below) |
| `WSP_REFUSED_PATHS` | `os.pathsep`-separated path fragments the harness must never open (held-out data) |
| `WSP_SANDBOX_MASK`, `WSP_CANARY_FORBIDDEN`, `WSP_CANARY_SITE_PACKAGES` | extra host paths to hide in the sandbox / to test as invisible |
| `WSP_EXCLUDED_GPUS`, `WSP_GPUS`, `WSP_GPU_ORDER` | cards the eval workers may / may not use |
| `WSP_GATE_HOST`, `WSP_GATE_PATH` | (client side) ssh host and absolute path of `wsp_gate` |
| `WSP_ENV_FILE` | optional shell file sourced by `wsp_gate` and the kernel supervisor |

tmux session names use the prefix `wsp-` (kernel: `wsp-kern-<run>`, workers: `wsp-w-<run>-<k>`).

## What is not included

The gateway, the kernel sandbox, `build_pool.py` and `build_kernel_inputs.py` are complete, and with `"fake": true`
in the session config the gateway runs end to end with `FakeKernelClient` / `FakeClient` (no GPU). Running real
sessions needs four pieces that this repository does not ship:

- the **hot-swap check** that every real eval worker runs at start-up (it verifies that swapping LoRA weights into
  the resident policy gives the same actions as a freshly loaded adapter): set `WSP_HOTSWAP_CHECK` to a module that
  provides it, otherwise `worker.py` stops with an error that points here;
- the **worker launcher and supervisor** (choose a GPU, build the resident adapter, start the workers under tmux,
  restart them): the worker's own sub-commands (`pick-card`, `make-resident`, `serve`) are included and can be run
  by hand; `wsp_harness/cards.py` holds the GPU bookkeeping for shared machines (`WSP_GPUS`, `WSP_EXCLUDED_GPUS`);
- the job that produced **S's probe records** read by `new_session.py --baseline-probes` (their format is in
  `probe_service.baseline_probe_reference`);
- the **agent driver** that launched the Codex CLI per session segment and enforced the wall-clock budget.

The practice plan is expected at `$WSP_BASELINE_OUTPUTS/plans/ss0_practice.json`
(`scripts/eval/make_plan.py practice --name ss0_practice --manifest --out <that path>`).
