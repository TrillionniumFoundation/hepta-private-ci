# Public WSP paired replication, e649

This isolated research directory contains a fixed-checkpoint experiment. Read
[PROTOCOL.md](PROTOCOL.md) for the preregistered sampling, scoring and budget.

The public patch was exactly reconstructed. Full shard SHA256 values:

- Parent: 04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696
- Candidate: fd1e42acdd118ac1b300d37500fd2885e75f5a09de3a33010d802bf7f737b553

All 488 raw tensors were checked; only the published two tensors changed,
affecting 130188 BF16 entries. The MLX adapter preserves raw BF16 norm offsets.
It binds every loaded language tensor and all config/tokenizer assets.

## Stopped experiment

The user directed this experiment to stop on 2026-12-02. The durable process
confirmed cancellation with exit code -15 at 11:50:25.940 UTC. Do not resume
this campaign. Active derivation, small discriminating experiments and code
improvements are the requested work; a long inference run is not a substitute.

The original formal run had a 24-hour budget and a fixed
2 MATH pairs : 1 IFEval pair prefix.
Its complete *future* matrix is 500*4*2 + 541*1*2 = 5082 generations.
The full matrix is not admitted to run unbounded.

- Host: Apple M5, 32 GiB; one unquantized MLX model at a time.
- Workspace: /Users/qianqi/hepta-pouw-wsp-e649
- Durable job: 1a234c416a2-50d7-1617
- Budget: 2026-12-02 03:19:56.413 UTC to 2026-12-03 03:19:56.413 UTC.
- Frozen manifest: 4694c055f16298df3a4b81da659824bd5b2e781761d174137f07efc9ecd0cd52
- Current status: cancelled at user direction; 76 attempts, 75 completed
  generations, 37 complete pairs and one incomplete pair.
- Final efficacy and retained-ability gates remain open.

The [stop observation](evidence/user_stopped_20261202_17dd.json) retains the
read-only report and confirms that all 49 frozen source files still matched.
The completed prefix has 25 MATH pairs (parent 3/25, candidate 9/25) and
12 IFEval pairs (parent 3/12, candidate 9/12). The remaining incomplete MATH
pair has only its candidate arm complete; it is not included in paired scores.
All attempts consumed at least 1,686,725 generated tokens and 30,284.498 seconds
of generation wall time. These costs are retained, including failed or
interrupted work. They do not establish an advantage over BP training.

These scores describe a small stopped prefix, with possible runtime and
difficulty selection effects. They do not close the full-matrix evaluation,
retention, Hepta learning, cross-user transfer, or useful-work gates. The
original source, protocol, first heartbeat and incomplete journals are preserved.

The two-question GSM8K TRAIN pilot completed 80344 tokens in 1431.55 seconds.
Parent samples each hit 32768 tokens (577.40 and 604.57 seconds); edited samples
stopped at 5185 and 9623 tokens (80.46 and 153.60 seconds). Peak MLX allocation
was 2.091 GB and observed process RSS was 5.009 GB. Separate post-hoc grading
found parent 0/2 and edited 2/2. This is a hardware pilot on training examples;
it is not a benchmark estimate, source-count scaling result, or proof that
editing replaces backpropagation.

## Code map

- exact_mlx.py, rebuild.py, runtime_pin.py: exact weights and inference identity.
- fetch_inputs.py: fixed public model, edit and dataset acquisition.
- grading.py, strict_ifeval.py, grader_pin.py: frozen scoring implementation.
- check_adapter.py, check_ifeval.py: numerical and official-checker admission.
- campaign_order.py, run.py: fixed pairing, writer lock and persistent deadline.
- report.py: complete-pair differences, missing denominators and failure costs.
- tests/test_campaign.py: nine controller/evidence controls.

Only the final stacked branch contains the complete runnable evaluation stack.
Earlier stages isolate backend, graders and reporting for review.

## Reproduce in a fresh Apple-silicon workspace

Keep the committed evidence unchanged. Copy code/, tools/, reference/,
requirements-runtime.txt and PROTOCOL.md into an empty work directory.
Use Python 3.14.3 and sufficient free space for both unquantized checkpoints.
Run these commands from that new directory:

~~~sh
python3.14 -m venv runtime-venv
mkdir -p evidence
runtime-venv/bin/python -m pip install --report evidence/pip_install_report.json -r requirements-runtime.txt
runtime-venv/bin/python code/fetch_inputs.py
runtime-venv/bin/python tools/prepare_grader_data.py
runtime-venv/bin/python code/rebuild.py
runtime-venv/bin/python code/runtime_pin.py
runtime-venv/bin/python code/strict_ifeval.py
runtime-venv/bin/python code/check_adapter.py
runtime-venv/bin/python code/check_ifeval.py
runtime-venv/bin/python code/grader_pin.py
runtime-venv/bin/python tests/test_campaign.py -v
~~~

A different host gets a new runtime identity. The complete model/data hashes
and resolved IFEval constraints must still match. Original wheel hashes are
reference evidence; the new pip report records that host's actual install.

The cancelled host workspace remains available for read-only reporting:

~~~sh
runtime-venv/bin/python code/report.py campaign/stage1-24h
~~~

A future bounded evaluation would require a separate question, budget and
admission. Do not regenerate admission files, edit frozen source/configs,
change environment packages, or restart this stopped campaign. Its interrupted
sample and cost remain part of the evidence.

## Evidence and limits

evidence/ contains mechanical exports from the run. Large models, environments,
wheels and caches are excluded. Complete per-sample raw outputs/tokens and the
full manifest remain in the durable host workspace; their identities and paths
are retained in the evidence records. Public sources are commit/revision pinned.

IFEval keys 1122 and 1129 expose an upstream symbol-to-random-letter substitution.
All 541 original rows remain. The frozen official profile checks g>=4 and m>=6
on those two rows; separate literal #/! counts do not replace its main score.

This is a cross-engine MLX profile with exact checkpoint bytes, not the author's
vLLM RNG/batching or private evaluation pipeline. A time-limited prefix has
limited power and possible runtime/difficulty selection effects. An interval
including zero does not establish no regression. No Hepta Cell learning,
A-to-B user transfer, learned-circuit advantage, PoUW validity or BP speedup is
established by this experiment.

