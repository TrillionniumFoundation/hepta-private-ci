# Pilot: outside check of the weight-space-programming Qwen result

A4A, 2026-11-04. Wiki page: `wiki/analyses/weight-space-programming-check-2026-11.md` in the offload repo.

## What the check asks

MIT CSAIL's post of 2026-11-02 reports that GPT-6 Astra edited 131,072 weights of Qwen3.5-0.8B and raised MATH-500
from 7.9 to 48.1 percent, evaluated in thinking mode with a 32,768-token cap, where the unedited model runs out the cap
on 93 percent of answers. The authors' own code also defines a thinking-off setting (`nothink35`, the model card's
non-thinking benchmark setting) with the comment "thinking looped at 0.8B", and reports no result for it. The check
asks whether the edit improves the model or repairs its thinking mode: how the edited model in thinking mode compares
with the unedited model in thinking-off mode, and whether the edit changes anything when thinking is off.

It checks the released edit and its evaluation. It cannot say how reliably Astra finds an edit; the authors' own
results table lists seven Qwen runs, of which three made no edit, three gained 4 to 6 points and one gained 40.

## Preregistered, so the pilot does not see the comparison

Ted decided on 2026-11-04 to register the check on OSF before the full run. The pilot therefore runs only:

- `think35`, the authors' protocol, on the unedited and edited models, 100 MATH-500 problems (seed 20261104),
  1 sample each: to confirm we reproduce their numbers and to measure throughput for the full run's cost;
- `nothink35` on 5 problems per model, written to `out/smoke/` and never scored: a check that the setting runs.

`src/grade.py` refuses to score any thinking-off output until `data/registration.txt` records the registration.

## Pins

| What | Pin |
|---|---|
| Authors' code and edit | `RikiyaT/lm_understand-logs` @ `4d09ba6d6a7e891dd8063974dfe81b3d78e3494f` (code MIT, logs CC BY 4.0), in `third_party/` and `edit/p50c/` |
| Unedited model | `Qwen/Qwen3.5-0.8B` @ `2fc06364715b967f1860aea9cf38778875588b17` |
| Edited model | `RikiyaT/Qwen3.5-0.8B-weight-space-programming` @ `d1671a178705bcab7644806d23c535517f35723b` |
| MATH-500 | `HuggingFaceH4/MATH-500` @ `6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be` (`data/math500_test.jsonl`) |
| vLLM | not pinned yet: the first release that loads Qwen3.5 is unverified; `setup` records what installs |

## Verified on node11, 2026-11-04 (CPU)

- `grade.py --selftest`: the authors' grader, run here, marks 400 of 400 of their released first samples as they did.
- `verify_models.py`: the base tensors match the edit's manifest, `apply_edit.py` rebuilds the edit bit for bit, and
  the Hugging Face edited model differs from the base in exactly the two edited tensors, both matching the evaluated
  checkpoint's hashes.
- The authors' per-problem results (`data/authors/`) recompute to their 7.9 and 48.1.
- `mcqa.py` in `third_party/` is an A4A shim, not the authors' file; only their unused loop diagnostics need it.

## Running it (Ted, on a rented GPU)

Pod: RunPod Secure Cloud A40 48 GB (the essay study's card; any 48 GB card such as an L40S or A6000 also works), CUDA
filter 13.x so the host driver is 580 or later, the RunPod PyTorch template, container disk 30 GB, volume 40 GB at
`/workspace`. node11's key must be in RunPod's account Settings, SSH Public Keys. No Hugging Face token is needed.

From node11, with the pod's direct TCP endpoint for port 22:

    bash scripts/pod.sh push <ip> <port> --go

Then on the pod, in `/workspace/wsp-check`:

    bash scripts/pilot.sh setup --go
    bash scripts/pilot.sh models --go
    nohup bash scripts/pilot.sh gen --go > out/gen.log 2>&1 &
    bash scripts/pilot.sh grade --go

Back on node11, before terminating the pod: `bash scripts/pod.sh fetch <ip> <port> --go`, which copies `out/` (not the
1.7 GB rebuilt edit) and checks hashes. Each command prints its steps without `--go`. Expected size: about 5 million
generated tokens for the 200 thinking-on answers (the authors' means are 30,868 and 22,037 tokens an answer), plus the
smoke test. Throughput for a 0.8B model on an A40 is not yet measured; that is what the pilot is for. `grade` projects
GPU hours for the full 500 x 4 run from the measured rate; the pilot's small batch makes that a high estimate.

## Pilot result (2026-11-06, A40, vLLM 0.33.0)

Thinking-on, 100 problems, 1 sample each: unedited 10.0 percent (the authors' 4 samples on the same problems: 5.5),
94 percent cut at the cap, mean 31,132 tokens; edited 52.0 percent (authors: 47.2), 30 percent cut, mean 21,992 tokens.
Generation ran at 1,947 and 2,273 tokens a second; each model load spent 14 to 16 minutes in vLLM start-up. The
thinking-off smoke outputs (5 problems per model) were checked for format only and never graded. A first attempt
failed before generating anything because FlashInfer's sampler needs a compiler the pod image lacks; `gen.py` now uses
vLLM's own sampler.
