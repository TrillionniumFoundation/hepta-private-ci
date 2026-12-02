# Frozen stage 1: exact public WSP edit, paired MLX evaluation

## Scope and immutable identities

This evaluates an already published, fixed edit of Qwen3.5-0.8B. It performs no
editor search, Hepta training, federated aggregation or Neural Circuit learning.
It is a new unquantized MLX evaluation, not a bit-identical replay of the
author's vLLM pipeline. No external inference API is used.

The edit code and NPZ are from RikiyaT/lm_understand-logs commit
4d09ba6d6a7e891dd8063974dfe81b3d78e3494f, exp8_math/runs/p50c/edit.
The parent is Qwen/Qwen3.5-0.8B revision
2fc06364715b967f1860aea9cf38778875588b17.

Exact full model shard SHA256:

- Parent: 04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696
- Candidate: fd1e42acdd118ac1b300d37500fd2885e75f5a09de3a33010d802bf7f737b553

The original apply_edit.py and st_numpy.py reproduce the two published edited
BF16 tensor hashes. All other 486 tensors remain bit-identical. The two edited
tensors change 130188 BF16 entries in total. Each inference worker audits all
320 loaded language tensors against the raw checkpoint, reversing the declared
conv-axis permutation for comparison. Vision tensors remain in the checkpoint
but are not used in text inference.

No model or KV quantization is allowed. Original BF16 normalization offsets are
kept and the addition of one is performed in FP32 at runtime; default MLX's
BF16-folded offset conversion is not used. Package versions, relevant inference
source/shared-library hashes, all scorer implementation files, upstream code,
data manifests and this protocol are bound in the run manifest. Both model
directories also bind the complete non-safetensors regular-file inventory and
file hashes, excluding download .cache directories. Workers reject modified,
added or missing config, tokenizer, chat-template or other model assets.

## Admission and engineering pilot

Only the first two published GSM8K TRAIN rows from the edit repository were
used for hardware admission. The 128-token diagnostic is explicitly truncated,
unscored engineering work. The actual paired training pilot has the original
32768-token cap, one sample per arm per training question. Its original records
have pending grades because the scorer was not admitted at pilot start; any
later pilot grades are separate records and do not rewrite those terminals.

No MATH-500 or IFEval model response is used to choose the edit, prompts, sampling,
budget, question order or grader conditions. Synthetic scorer fixtures verify
the grading path; they are not model performance results.

## Frozen panels and sampling

MATH-500 uses HuggingFaceH4/MATH-500 revision
6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be. The original test.jsonl SHA256 is
35dc41080a3680858b27fa7e0533d2d547825316fc5dafe5d316f4ccc5a06132.
All 500 original questions are retained. The complete future target has four
replicates per question for both arms.

IFEval uses all 541 original rows and the original strict checker from
google-research/google-research commit
e6890f85757dd84e27ca6df2dd30651dafad28e0. Its complete future target has one
sample per question per arm. This is a narrow instruction-following retention
panel, not a test of all retained knowledge or capabilities.

The admitted stage interleaves exactly two complete MATH pairs followed by one
complete IFEval pair. Each panel uses the ascending byte order of
SHA256("hepta-wsp-e649:question-order:{item_id}"). Parent/candidate first order
alternates by global pair index. Each pair is adjacent, with only one model
loaded at a time. The first replicate covers each panel before MATH replicate
two, then three and four. If one panel's first pass is exhausted, finish the
other's first pass. Stage 1 is a time-limited prefix, not the complete matrix.

MATH prompt: original problem, newline, then
"Please reason step by step, and put your final answer within \boxed{}."
IFEval uses the original prompt without a math instruction. Use the pinned
tokenizer's chat template with thinking enabled for both.

Both panels and arms use temperature 0.6, top_p 0.95, top_k 20, presence penalty
1.5 and exactly max_new_tokens 32768. Prompt length over 2048 is an explicit
failure under the author's 34816 total-context allowance; no truncation or
cache clipping is allowed. Presence counts all generated tokens, excluding
prompt tokens. Apply temperature before top-k and top-p, using vLLM v0.33.0's
ascending threshold/tie reference. Default MLX sampling is not equivalent.

Master seed is zero. For item i and replicate r, use the uint32 little-endian
value of SHA256("hepta-wsp-e649:0:{i}:{r}") bytes 0..3. Both arms use the same
sample seed. This differs from vLLM's global RNG stream and four-output
batching. MLX kernels and RNG may change generated trajectories despite exact
weight bytes. No cross-backend equality of logits or outputs is claimed.

## Mathematical and retained-ability scoring

Math extraction is copied from the pinned author's mathqa.py, including the
last box rule, an unclosed-last-box failure, and its handling of a closing
thinking tag. Evaluate with math-verify 0.9.0 and latex2sympy2_extended 1.11.0.
Preserve extraction, parse failures and exceptions. Token-limit outputs and
outputs with no final box remain in the completed-generation denominator.

IFEval retains the original data and strict checker. The answer passed to the
checker is the text after the last </think>, with terminal EOS control markers
removed. With no closing thinking tag, the instruction-visible answer is empty.
This answer selection is an explicit condition of this thinking-enabled profile.

The pinned official LetterFrequencyChecker changes non-ASCII-letter symbols to
a random ASCII letter. This affects original key 1122 ("#" at least 4) and
1129 ("!" at least 6). No rows or kwargs are edited or deleted. Before any
benchmark generation, each official checker is constructed with the uint64
little-endian value of SHA256(
"hepta-wsp-e649:ifeval-checker:0:{item_id}") bytes 0..7. All 541 resolved
constraint sets are frozen and revalidated. Both arms use the identical
construction seed. langdetect.DetectorFactory.seed is fixed at zero.

Frozen constructor profile SHA256:
416608e35a25393d33422a16f6a652e558d0fb97c6b2354f3d2d564d8aba8f8c

Key 1122 resolves to letter g at least 4, seed 3633602831589917961.
Key 1129 resolves to letter m at least 6, seed 3050811091822227138.
The main score is the full frozen official profile, including both rows. A
separate sensitivity record reports the two original symbol counts and whether
they meet the original thresholds; it does not replace the main checker or
remove rows from its denominator. If a row is outside the observed prefix,
that sensitivity record says "not observed." This known upstream mismatch
limits literal instruction-compliance interpretation.

Admission covers 26 numerical sampling fixtures, original-offset normalization,
presence history, five mathematical equivalence/extraction fixtures, nine
strict IFEval positive/negative fixtures, and two synthetic responses on all
541 original IFEval specifications, spanning 25 instruction types. These checks
must have zero errors before formal generation.

## Resource budget and recovery

The approved stage has a maximum 24-hour wall budget, starting once at the
first formal orchestration and including model loading, tensor audit,
generation, scoring and worker overhead. The absolute deadline is written
durably and cannot be reset or extended by a restart.

With less than 2400 seconds remaining, do not admit a new question pair.
A pair with its first arm complete may finish its missing arm until the global
deadline. At that deadline, terminate only this task's worker; preserve its
raw partial journal and all other evidence. The terminal report explicitly
lists any incomplete pair. A 40-minute admission guard is conservative relative
to the long training pilot but cannot guarantee completion under host contention.
The detached outer job has a short shutdown/reporting allowance, not additional
generation time. No future stage, hourly task or recurring automation is started.

Use one MLX worker, a 6 GiB MLX allocation limit and 512 MiB cache limit.
This is an allocator limit, not a claim that all process RSS is capped at 6 GiB.
Run in the task-owned, isolated system-site-packages venv; shared packages are
read-only and hash-bound. Do not affect existing services.

Each sample has create-only attempt directories, prompt/tokens, a journal
fsynced every 256 generated tokens, raw output, per-sample wall/CPU/memory data,
and atomic terminal evidence. Complete evidence is reused only after identity
and raw-hash validation. Interrupted samples retain their partial tokens and
are retried only with the same seed in a new attempt under the original
deadline. There is no mid-token KV-state recovery. All failed and repeated work
remains in cost accounting. A writer lock prevents concurrent orchestration.
A worker failure stops the invocation; any controlled recovery is recorded and
cannot change the edit, settings, panel order or global budget.

## Reporting and interpretation

Report attempted, completed, graded, missing and unattempted counts separately,
by panel and arm. A paired correctness difference requires both arms to be
complete and graded. Unpaired outputs are retained but do not become
single-arm evidence for the paired effect. Report cap rates, load/audit cost,
token count, generation and whole-job time, CPU, MLX and process memory, and all
failed attempts. Durable partial-token counts are lower bounds if a process is
interrupted between journal flushes.

Average paired differences within question, then bootstrap questions (10000
draws, fixed seeds 649 for math and 650 for IFEval) for the descriptive 95%
interval. Never treat four samples of one question as independent questions.
One observed question gets the uninformative bounded interval [-1,1]. The
time-limited random-order prefix and possible runtime/difficulty correlation
limit population inference; identical observed differences can produce a
degenerate empirical bootstrap interval. An interval including zero does not
establish retained ability or absence of regression.

The full future target has 5082 generations: 500*4*2 math plus 541*1*2 IFEval.
It is not authorized to run unbounded in this stage. The original author's
search cost, this exact reconstruction cost, preparation/download failures,
pilot and evaluation costs are separate. A quick fixed patch application does
not prove that discovering edits is cheaper than BP or that the edit generalizes
to new checkpoints, users, tasks or a decentralized foundation model.

