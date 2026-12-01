# Fixed-file public trajectory schema readback

This is an exploratory data-identity and literal-join inspection. It admits zero
rows to the Cell science protocol. It executes no model, task, evaluator or
training, and reads no old digits source or consumed final. The unchanged
protocol and its missing bindings remain blocked.

## Actual source files

| Dataset                                                                                                                           | Fixed revision                             | Parquet bytes |  Rows |
| --------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ | ------------: | ----: |
| [SWE-Gym](https://huggingface.co/datasets/SWE-Gym/SWE-Gym/tree/bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb)                          | `bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb` |    43,644,473 | 2,438 |
| [OpenHands SFT](https://huggingface.co/datasets/SWE-Gym/OpenHands-SFT-Trajectories/tree/4aaa5a4a4b5861f4799d2336908760c190ac3b17) | `4aaa5a4a4b5861f4799d2336908760c190ac3b17` |    10,379,409 |   491 |

Both complete original files were downloaded from these revisions, then matched
to their advertised LFS SHA-256 and byte length before decoding. Their combined
payload is 54,023,882 bytes, below the 100 MB inspection budget. The fixed cards
declare MIT; this inspection makes no separate claim about user consent,
provider authorization or every underlying repository's licensing obligations.

The actual SFT schema is only `messages: list<content:string, role:string>`.
There is no top-level instance ID, run ID, model identity, outcome or usage/cost
field. Its split is named `train.success.oss`; the name is not an independently
replayed success result. The 19,260 user/assistant messages do not identify
19,260 people: message roles are serialized dialogue roles.

## Literal join and its limits

The reader uses only task identity, repository, base commit, version and problem
statement columns. It does not decode gold patch, test patch or test-result list
columns. After inspecting the first three physical rows, it checks every trace's
first user message against the complete fixed task file. The problem statement
must equal the contents of one literal PR-description frame, without trimming,
case folding, newline normalization or fuzzy matching. The workspace directory
must also match that task's repository and version.

- All 491 traces have a description match; 487 have exactly one and their
  repository/version directories all agree. Those 487 traces cover only 290
  distinct task IDs.
- Four traces remain ambiguous after including the directory. Physical rows 135
  and 254 match `getmoto__moto-7335` and `getmoto__moto-7331`; row 186 matches
  `iterative__dvc-5126` and `iterative__dvc-5188`; row 312 matches
  `getmoto__moto-5513` and `getmoto__moto-5515`. Each pair has different base
  commits. The reader retains both candidates and selects neither.
- The task file has 2,438 distinct IDs but 2,410 distinct descriptions: 24 groups
  of two and two groups of three. The SFT file has 491 different decoded
  trajectories but only 293 different first-user messages.
- Among the 290 unambiguous tasks, counts of tasks with 1 through 10 trajectories
  are respectively 184, 73, 8, 11, 6, 3, 2, 1, 1 and 1. A later split must keep
  related trajectories together; these counts do not establish independence.

This is a derived association within two pinned files, not an authenticated
producer-issued execution receipt. No matched instance ID occurs literally in
the first user message. Twenty-five unique matches contain their task's base
commit somewhere in that message; an incidental literal is not proof that the
episode executed that checkout. Four ambiguous rows are not silently dropped
from any reported denominator.

## Reproduction and retained evidence

`EVIDENCE.zip` retains the actual metadata responses, fixed cards, bounded
decoder package, original and formatted inspection sources, complete decoded
readbacks and member manifest. `PROVENANCE.json` gives original input hashes,
decoder integrity, runtime identity and archive identity. The 54 MB source
parquets remain identified by their immutable upstream URLs and hashes; they
are not duplicated in this repository. The Node executable is identified, not
bundled.

The decoder is dependency-free `hyparquet` 1.33.2; its npm SHA-512 integrity was
verified before extraction. It decodes the files' actual SNAPPY format. Place
the two hash-verified originals at `gym.parquet` and `sft.parquet`, and the
verified package at `decoder/package`, adjacent to these scripts. Running
`node inspect_sample.mjs` and `node inspect_join.mjs` in a fresh directory reads
data only and creates new outputs without overwriting earlier results.

The published scripts were formatted before their actual read-only execution.
Their complete JSON outputs equal the initial outputs byte for byte. Final
repository formatting followed those reads; no subsequent task or model was
run. No workflow, frozen protocol, scientific threshold or qualified Cell
algorithm changes here.

Peer review found that the initial reader hashed a file and then reopened its
path for decoding. The published reader instead decodes the exact verified
buffer range. All earlier sources and outputs remain in the archive, and the
corrected reader's outputs are identical. Distinct joined task IDs are counted
only after both the literal description and directory agree.

## Remaining admission boundary

This success-only collection supplies neither the failed-attempt denominator
nor complete teacher/acquisition cost. A task environment and exact evaluator
still need their own verified binding and execution; message content does not
provide that authority. A real semantic adapter, declared objective/targets,
permission boundary and grouped training/selection/retention/final allocation
also remain absent. The 64-feature, 16-action and total 256-training-row limits
are unchanged. No result here is a task-quality, online-user, retention,
training-speed or foundation-model result.
