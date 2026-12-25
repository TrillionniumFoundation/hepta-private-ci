# Submitted weight programs

The four programs below were written by an LLM agent (the Codex CLI with **GPT-6 Astra**, reasoning effort `high`,
codex-cli 0.162.1) acting only through the seven tools of the harness (`harness/`), one program per session. Each
was accepted by the gateway after a bit-exact rebuild of the submitted adapter in a fresh sandbox. The program text
is kept **verbatim** (byte for byte, taken from the `submit` call of the session log); `rationale.txt` is the
rationale the agent submitted with it. Directories are named by the strength s the session submitted.

| Dir | Date (UTC+8) | Wall time | Tool calls | Program | sha256 of `program.py` |
|---|---|---|---|---|---|
| `session_s3/` | 2026-11-16 | 0.97 h | 16 | ridge map on A, s = 3, C_g = 1/4 C_a + 3/4 C_anchor; flow-time MLP projected onto the guard null space (90% energy) | `e73dbccb487c8a0c5310f5eec05962991b1faa5f95da2e8239396751b8892999` |
| `session_s0.5/` | 2026-11-19 | 0.41 h | 12 | ridge map on A, s = 0.5; flow-time MLP update zeroed | `a71e05b9a1d482e1b5f71bcda19922ef040d174f934c7abae420e2d59255cccc` |
| `session_s4_a/` | 2026-11-19 | 0.43 h | 13 | ridge map on A, s = 4, C_g = 1/4 C_a + 3/4 C_anchor, mu relative to the whole system matrix; flow-time MLP as in `session_s3` | `c6ca04fe3de4fd8041d11a387089c0dcc3db8aa577495a031ce0024871504d19` |
| `session_s4_b/` | 2026-11-19 | 0.44 h | 15 | ridge map on A, s = 4, C_g = 3/4 C_guard + 1/4 C_a; flow-time MLP as in `session_s3` | `f9b0ef7034d29fae085d5cc2fd34f6b40e8a47d8c3772947c636cdeeb6e25dd2` |

Check: `shasum -a 256 programs/*/program.py`.

- `session_s3` is the origin of the paper's recipe **ALTER-R (F_s)**: the paper re-runs this program at other
  strengths by calling its `build_ridge(s)` (s in {0.3, 1, 3, 10}), and the ablation changes one line of it per
  factor. `wsp_cl.operators.recipe_fs(base, stats, s)` is a library re-implementation with the same floating-point
  operations (`tests/test_programs.py` checks bit-identity with this file, and with the ablation's line edits, on toy
  statistics).
- The paper's "agent sessions, as submitted" rows evaluate the four programs as they are; its best session is
  `session_s0.5`.
- The two s = 4 sessions were independent sessions that happened to submit the same strength (`_a` ran first).

## How the programs are run

A program defines `build()` and may use only these names of the kernel prelude
(`harness/wsp_harness/kernel_prelude.py`; full list in `harness/prompts/editor_p2/TOOLS.md`, section 4):

| Name | Meaning |
|---|---|
| `MODULES` | tuple of the 130 adapted module keys of pi0.5's action expert, `sorted` (lexicographic) |
| `S_LORA_A(key)`, `S_LORA_B(key)` | the gradient LoRA S's factors (float32, scale 1) |
| `ACTS(role, key)` | `{"n", "mean", "second"}` input statistics; roles `newtask`, `guard_practice` (all guarded practice inputs), `guard_practice_a` (tier a only) |

`build()` returns `{key: (B', A')}`. Outside the harness:

```bash
python -m wsp_cl.program_env --program programs/session_s3/program.py --s-dir S_DIR --stats STATS_DIR --out OUT_DIR
python -m wsp_cl.program_env --program programs/session_s3/program.py --entry build_ridge --arg 0.3 \
    --s-dir S_DIR --stats STATS_DIR --out OUT_DIR                       # the same program at s = 0.3
```

Bit-exact reproduction of the paper's adapters additionally needs the same numpy / scipy / OpenBLAS build and
`OMP_NUM_THREADS=8`; on other builds expect differences at float32 rounding level.
