# WeightCode public SCAN reproduction and explicit-grammar control

## Observed result

The published WeightCode parameter program was executed against its actual
803,975-parameter Transformer. In the explicitly identified 64-row batching
profile it changed 257 parameter entries and reproduced the published child's
semantic parameter hash exactly. New-task sequence exact match was 2,563/2,568
(99.80529595015576%), from 0/2,568 for the parent. Old-task exact match stayed
996/1,000, with zero previously correct old rows broken.

This is evidence that a program can install a substantial new capability into
this particular pretrained neural model without backpropagation during the
replayed edit. It does not establish replacement of foundation-model pretraining,
end-to-end superiority to BP/PEFT, blind generalization, or useful-work payment.

A separate post-hoc control implemented the complete grammar already supplied
in the original model specification. That fixed interpreter achieved 2,568/2,568
new and 1,000/1,000 old exact matches without model inference or training. Its
predictions do not consult labels; labels are used only for scoring. It is a
task-specific control, not a foundation model or a preregistered blind benchmark.
It demonstrates why a neural improvement alone is insufficient to establish
economic utility: the evaluation must include the strongest cheaper alternative
available under the same task information.

## Exact source and public inputs

- Official repository: [Gen-Verse/WeightCode](https://github.com/Gen-Verse/WeightCode),
  commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a`; all 558 Git blobs checked.
- Paper: [WeightCode, version 2](https://arxiv.org/html/2611.25476v2).
- Public artifacts: [Boom5426/WeightCode](https://huggingface.co/datasets/Boom5426/WeightCode),
  revision `4c27541829737b8a4c438634d12792043409706d`.
- SCAN source: [brendenlake/SCAN](https://github.com/brendenlake/SCAN), commit
  `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f`.
- Instance `ncc5c260f`; session `s9be29c2c302e4daa`; public program
  `centroid_meanrow_floor.py`, SHA-256
  `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`.
- Child semantic parameter SHA-256:
  `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`.
- Canonical test semantic SHA-256:
  `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`.

Nineteen public input files (15,411,750 bytes) were checked against the pinned
upstream checksums and source blobs. Source acquisition and verification took
6.127357718 seconds; separately recorded input preparation took 153.820349074
seconds. Those observations are not an authenticated full-cost accounting.

## Execution profiles and failures

All attempts are retained. A later successful profile does not replace an
earlier failure or qualify the original environment.

| Attempt | Observed outcome | Owned wall seconds | Owned CPU seconds |
| --- | --- | ---: | ---: |
| Original preflight | Failed: `socket.if_nameindex` returned EPERM | 0.213516060 | 0.081064 |
| Procfs network inspection | Failed: original bwrap network setup returned EPERM | 1.515884691 | 2.342030 |
| Nested offline network; original 512-row batch | Failed: program exit 137 | 20.900784577 | 72.735992 |
| Nested offline network; explicit 64-row batch | Completed; exact published child and scores | 81.716125033 | 323.668632 |
| Post-hoc explicit-grammar control | Completed; 100% on both sets | 1.215771100 | 1.463408 |

The cause of exit 137 was not established. It is not labeled an OOM result.
The four replay attempts total 104.346310361 wall seconds and 398.827718 CPU
seconds. Including the grammar control, the five observed execution trees total
105.562081461 wall seconds and 400.291126 CPU seconds. These are sums of the
specified observed scopes, not throughput or an end-to-end service bill.

The nested-network profile starts with a separate `unshare -Urn` network namespace
and checks that it differs from the host, exposes only loopback, and has no IPv4
routes. The inner bwrap invocation adds `--share-net` to reuse that already
offline outer namespace; its other filesystem, process/user isolation and
resource arguments remain recorded. This is an explicit environment adaptation,
not a claim that the upstream sandbox invocation was unchanged.

The bounded profile changes only the forward implementation's `CHUNK = 512`
constant to `CHUNK = 64`, and binds the resulting forward hash in a separate
instance. The AST difference was checked. Sixty-five original experience rows
crossing the 64-row boundary produced bit-identical logits (maximum difference
zero). All original weights, public program, task/experience data, evaluation
rows, edit constraints and retention constraints were retained. The successful
profile does not qualify all original-512 executions or their timing.

The public program retained its 300-second limit, 8-GiB address-space limit and
four-thread setting; the owned wrapper retained a 600-second wall cap and
five-second cleanup allowance. These are configured limits and host observations,
not remotely authenticated resource enforcement or complete physical cost.

## What the computation actually did

The edited model is a small Transformer, not a lexical lookup masquerading as a
neural forward. Its original forward uses float64 arithmetic with float32 output.
The program forms the jump embedding from known primitive embeddings and derives
a jump readout row and bias using old-task margins and grammar-generated forward
probes. The resulting three affected tensors contain 257 changed entries.

The program's output reports 76,050 old primitive positions for its margin
calculation, 964 jump commands with 3,970 positions, and 398 old training primitive
positions. It therefore performs substantial forward work; counting only the
final weight writes would misstate the cost. Program execution plus patch
construction took 54.154818266 seconds; evaluation took 25.580962806 seconds;
the whole payload took 81.175455167 seconds before owned handoff overhead.

The grammar control's prediction and scoring loop took 0.045136069 seconds.
Its complete payload took 1.052016756 seconds and its owned tree took
1.215771100 seconds. Interpreter construction and the assistant's reasoning cost
were not measured, so these timings do not constitute a full-cost speed ratio.

The replay uses an already published selected program, selected model, known
training evidence and known evaluation task. It excludes the original LLM program
search, unsuccessful candidate programs, original model pretraining, runtime
installation, tool overhead and full infrastructure costs. No BP or PEFT baseline
was trained in this experiment.

## Meaning for Hepta and useful-work verification

This supports keeping direct parameter programming as a candidate learner beside
analytic readouts, gradient-based adaptation and distillation. Admission still
needs fixed interface/schema checks, bounded execution, retained parent behavior,
an independent evaluation, explicit adoption and later useful requests. The
replayed child was not installed into a live Hepta Cell in this experiment.

For this SCAN task, a proposal claiming reward solely for the neural accuracy gain
would miss the stronger explicit-rule alternative. A utility gate should compare
the candidate with relevant deterministic, retrieval, analytic and learned
baselines under declared task information and complete measurement scopes.
Evaluation labels, program search and selection history must remain separated
from a genuinely new assessment rather than being called blind retrospectively.

There is no authenticated third-party execution, funded contract, actual-user
consent record, independent real-user use, FinalUse, reward authorization or
production activation here. All such flags remain false. Original Hepta,
Trillionnium-Chain and WeightCode qualification records are not rewritten.

## Retained evidence and reconstruction

`EXECUTION.tar.gz` contains `ARTIFACTS.json`, `OBSERVATION.json`,
`RUNTIME_POSTRUN.json`, this report, `restore.py`, and content-addressed `cas/`
objects. The index preserves original relative paths, file sizes, modes and
SHA-256 hashes. It includes all five attempt requests/profiles/results, owned
collector events and stdout/stderr, adapters, the public source tarball and
source tree, pinned inputs, the exact generated child/deltas, predictions and
the batching comparison. Third-party notices remain in the upstream archives.

After unpacking the evidence archive, run `python restore.py NEW_EMPTY_DIRECTORY`
to verify and restore the indexed files without executing them. The source
archive is retained as `source.tar.gz`; `source-tree.json` and
`source-verification.json` bind its Git contents. Historical launcher scripts
contain the original local paths and observed request identities. Moving their
files is not permission to reuse a completed request or overwrite an observation;
a new execution needs a new declared request and fresh output location.

`RUNTIME_POSTRUN.json` records the Python executable and NumPy package files after
the runs. Its 413 NumPy file hashes and interpreter hash are a post-run inventory,
not an execution trace or a complete operating-system/runtime closure. All costs
and process identities here are locally observed, not network consensus evidence.
