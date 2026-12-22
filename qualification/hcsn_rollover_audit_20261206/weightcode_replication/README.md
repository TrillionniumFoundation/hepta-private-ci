# Independent replay of the published WeightCode SCAN program

## Observed result

The unmodified published program rebuilt the exact published child network and
reproduced the complete official SCAN example. This is execution of an external
research artifact, not our own least-squares implementation.

| Held-out commands | Count | Parent exact match | Rebuilt child exact match |
|---|---:|---:|---:|
| New compositions containing `jump` | 2,568 | 0 / 2,568 (0%) | 2,563 / 2,568 (99.80529595%) |
| Old commands | 1,000 | 996 / 1,000 (99.6%) | 996 / 1,000 (99.6%) |

Exactly 257 of 803,975 stored parameters changed, in `tok_emb.weight`,
`head.weight` and `head.bias`. The rebuilt child content hash was
`6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`, identical to
the published child. The official `matches_paper` and `replay.exact` flags are
both true. See `official_result.json`, the original result copied without edits.

## Provenance and execution

- Paper: https://arxiv.org/html/2611.25476v1 (preprint, 2026-11-19).
- Code: https://github.com/Gen-Verse/WeightCode , pinned commit
  `297c24db4b63c09a78d3552ac5f90865eaf95c9a`.
- Public artifacts: https://huggingface.co/datasets/Boom5426/WeightCode , pinned
  revision `4c27541829737b8a4c438634d12792043409706d`.
- SCAN source: https://github.com/brendenlake/SCAN , pinned commit
  `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f`.
- Published program SHA256:
  `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`.
- Held-out test content SHA256:
  `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`.

The upstream MIT license, README, requirements, launcher, replay logic and both
downloaded executable files were reviewed before execution. The SCAN replay
requires only Python >=3.12 and NumPy >=2.3; it does not require Torch, a GPU,
a language-model call or an account. This run used Python 3.12.16, NumPy 2.3.5,
two BLAS threads and the official resource-limited, unsandboxed runner for the
published, hash-verified program. The program had a 300-second wall limit and
2 GiB address-space limit; the whole wrapper had a 900-second limit. No source
algorithm or forward computation was changed. Evaluation batch size was 128;
the original forward pass already chunks its internal work.

Twenty downloaded artifact files occupied 16,316,417 bytes, with all hashes
verified against the pinned manifest or SCAN hashes. The source archive was a
separate 4,069,854 bytes. Checkpoints and expanded source stay outside this
qualification package. We did not install large optional dependencies.

## Measured time and its scope

| Stage | Seconds |
|---|---:|
| Pinned source archive download and extraction | 6.5964 |
| Artifact download, before the numerical run | 88.6901 |
| Program recomputation, staging and patch verification | 66.3542 |
| Both networks on all held-out commands | 30.2590 |
| Wrapper start through complete official result, with cached downloads | 97.6988 |

Timings come from monotonic stage logs; the program number includes framework
overhead and is not a kernel-only measurement. These exclude original model
training and the author's program-discovery session. No matched BP training
baseline was run here. Thus this reproduction confirms practical replay of a
kept program, not a training-speed advantage over BP.

After the official result was successfully written to the work directory, the
workspace briefly ran out of disk space while copying the result and receipt.
The wrapper consequently exited with code 1. The original result and complete
stage log survived; they were copied back without rerunning the model once
space became available. `replication_receipt.json` explicitly records this
recovery and the original persistence error. Peak-memory telemetry was not
recoverable and is null, rather than estimated. The experiment's success and
the failed initial persistence are separate recorded facts.

## What the program actually computes

The published `centroid_meanrow_floor.py` reads the target network and writes
three changes. It replaces the `jump` embedding by the mean of the existing
`walk`, `look` and `run` embedding rows. It replaces the `I_JUMP` output row by
the mean of the corresponding three action rows. It then computes a bias from
the parent network's output margins on grammar-generated old commands. In this
run it examined 76,050 primitive-output slots, found a margin floor of about
9.204 and used 90% of that floor, about 8.283, as the bias increment. Its
diagnostics also used 964 generated jump commands, with 3,970 inferred jump
slots, and 64 provided old labelled command rows.

This recomputes a model-dependent edit; it does not load a fixed delta. The
program has been rerun here on the same released parent. We have **not**
independently replicated the paper's transfer study on five independently
trained vision models. Exact same-parent replay and cross-model generalisation
are different evidence levels.

The grammar is supplied task knowledge. The program can enumerate inputs from
that grammar and query the parent without their held-out labels; the evaluation
split is held out from the discovery checks, not guaranteed to be absent from
all grammar-generated, label-free forward queries. This matters when comparing
the result with representation learning from unstructured multimodal data.

### Why old behavior can be preserved

On a command with no `jump` token, replacing only that embedding leaves all
hidden states unchanged. For a fixed hidden state, the new jump logit is the
mean of the old walk/look/run logits plus the computed bias. Other output logits
stay unchanged. If that bias is below the gap between the correct old logit and
the three-logit mean on a protected slot, that slot remains correct. This is a
transparent, conditional margin certificate.

The actual program takes its minimum over slots whose original winner is one
of the three primitive actions. That alone is not a proof for every turn/end
slot, every possible input or future model change. The complete held-out test
empirically preserved all previously correct old commands. A Hepta editor
should similarly distinguish an analytic local certificate from measured
closed-loop retention.

## Reproduce

Use a clean checkout of the pinned upstream commit. Do not install the optional
training extras for this example. With Python >=3.12 and NumPy >=2.3 available:

```bash
python reproduce_scan.py \
  --source /absolute/path/to/WeightCode \
  --work-dir /absolute/path/to/temporary_scan_work \
  --output-dir /absolute/path/to/scan_receipts
```

The wrapper verifies the complete clean source-tree fingerprint before import,
the upstream pinned artifact hashes before use, and the reviewed forward/program
hashes before execution. It rejects changed source trees. An optional
`--prepare-only` downloads and verifies the artifacts without running the
program. A clean archive of the pinned commit can be obtained from the URL in
`source_download.json`; its exact archive hash is recorded there. Git metadata
and Python bytecode caches are excluded from the source-tree fingerprint.

## Consequence for Hepta

This is positive, independently checked evidence that an interpretable
mechanism can be turned into an executable, gradient-free weight-edit program.
The useful analogue is to diagnose a Hepta dynamical mechanism, solve feasible
semantic constraints, recompute the edit from each target model and validate
retention. It does not show that arbitrary dual-channel edits are feasible, that
an agent can learn every needed hidden representation, or that a full multimodal
encoder can be trained more quickly than by BP. The separate analytic editing
module supplies local feasibility and rollback machinery; a real Hepta program
still needs a task, an independently held-out evaluation and a cost-matched
learned-representation baseline.
