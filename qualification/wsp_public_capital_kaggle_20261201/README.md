# Public capital-edit replay on a HeptaRuntime Kaggle allocation

This entry connects the already frozen public capital-edit study to one ordinary
T4 worker. It does not change the scientific candidate, inputs, scoring, or the
20-cell schedule. The initial entry publication precedes every provider dispatch
and model call for this request.

## Scientific question

Replay the one published `capital_fable_s2` edit from
[`y3nk0/weight-space-programming-study`](https://github.com/y3nk0/weight-space-programming-study/tree/82a218c340b4ba32b5f224d552100090cd70a69e)
on the exact public Qwen2.5-0.5B release. Compare KEEP, KEEP with the original 16
ICL demonstrations, FULL, KEY_ONLY (gate and up rows), and VALUE_ONLY (down column)
under the original, QA, arrow, and word/answer templates. Each of the 20 cells
uses all 114 published evaluation rows, in four batches of 32, 32, 32 and 18.

The study replays an existing stored edit. It has zero new editor calls, gradient
steps, hyperparameter searches, hidden test probes, Hepta model calls, or random
world draws. It is not a blind benchmark, a complete reproduction of all author
runs, or evidence of Hepta NDU improvement. ICL receives demonstrations at
inference time; its information and compute are not equal to those of the edited
zero-shot arms. The chosen FP32/eager-attention profile is independently fixed
and is not asserted to reproduce the author's original numerical environment.

The scientific source and protocol are in
`qualification/wsp_public_capital_replay_20261201` at parent commit
`50f4323d4fa1932943685746f4e1a49e1b97d124`. The active protocol is 11,404 bytes,
SHA-256 `627fb80a4e2b1a9a192c91f906fb7af29138c68ad79850cb9c9e6b12871bbfe7`.
Its preceding 10,686-byte freeze remains preserved as superseded before any
dispatch. The sole scientific-source change is a forward-observation gate:
every nonempty batch must expose at least one balanced root-model hook call;
the completed study must expose 80 through 1,280 balanced calls.

## Input and execution binding

`build_entry.py` reads the frozen protocol, authenticates every public source and
input, creates the deterministic 22-member source ZIP, and embeds it in the
single provider script. This preparation only parses Python and checks file
bytes; it imports no model library and makes no provider request.

`account_run.py` uses the existing account routing and isolated OAuth loader,
with the installed loader's whole-file SHA-256 pinned. It uses the three unchanged
create-only adapter sources beside it. Account selection and credential files
remain outside this public source package. There is one fixed request ID,
`wsp-icl-capital-v1-20261201`. An uncertain original submission cannot trigger
another submission. GPU image, T4 selection, private kernel, internet access,
source SHA and version/session receipts belong to the formal adapter ledger.

The remote bootstrap verifies the complete embedded ZIP and the worker envelope
before importing its own code. The worker first records package versions and
missing package names without loading Torch or a tokenizer. Versions must fit
the frozen compatibility ranges; an unavailable package does not trigger pip or
a replacement environment. It then reads eight exact public Hugging Face assets
once, anonymously, into `/tmp/hepta_public_icl_v1/cache`. Complete size and
SHA-256/Git-blob identity are checked before local-only model loading. The public
988,097,824-byte safetensors file never enters the output artifact directory.

## Observation and restoration

The scientific runner retains all predictions, returned generations, forward
attempt/return records, per-batch CPU and CUDA-synchronized wall times, complete
parameter/buffer hash maps, and per-cell edit/restoration records. It restores
the 2,688 original FP32 words by copying them; it never subtracts a delta or
reloads the model to hide a failed restoration. Full parameter and registered
buffer identity must be restored after every cell. The two previously executed
stdlib controls exercise addressing and normal/partial/error restoration with
manufactured data; they are not Torch, GPU, or real-model qualifications.

`gpu_owner.py` owns one reviewed worker with CPU limits 600/601 seconds and a
900-second wall deadline, including download, input hashing and model load. It
uses wait4 for the actual child CPU receipt. This CUDA profile requires unlimited
inherited virtual address space; it does not claim a physical-memory limit or
the older 2 GiB address-space qualification. The model file requires its larger
1 GiB per-file ceiling. A 1,020-second provider observation timeout is requested;
provider enforcement is not inferred from that request.

After proved worker reaping and absence of children, the bootstrap writes a
complete `hepta-artifact-manifest-v1` covering every regular output file. An
uncertain cleanup state produces only its own bounded receipt and no traversal
or manifest of potentially live output. Artifact retrieval must verify the
original kernel/version/source binding, whole HTTP lengths and the complete
manifest. A failed runtime admission or incomplete scientific prefix remains a
failure; there is no automatic rerun, batch shrink or candidate replacement.

CPU receipts include nested costs once. CUDA-synchronized batch wall time is
recorded; GPU active-kernel time, provider startup and final interpreter tails
are not represented as measured GPU compute.

## Publication pins

| Object | Bytes | SHA-256 |
| --- | ---: | --- |
| Account protocol | 2,177 | `5f6b0f06db0f749186ea82cf61b2c39e8e464475dc2cebec211bcf2b6207c002` |
| Worker envelope | 3,503 | `8922d09ddc62459cabc451f155c9428eaeec17eca75e2ad06b31ee8e966ceb3b` |
| Source bundle | 75,184 | `ce5371b90139af78382b9db2c0ebc27c391d6798a0aa1f476ba5ea98117b3f3c` |
| Provider payload | 109,462 | `357552cb08c6f016965f735692b9a541cc4974d1e7e34f0253954aa0b1bfee97` |

These are preparation identities, not scientific results. Original dispatch,
download, failure and completed-result receipts must be reported separately.
