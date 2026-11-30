# Native readout and Circuit integration qualification

This is fresh local execution on the exact composition commit
`48ad021075fbd44663a8166468a151fc28359ed3`, tree
`b2a6531db9d1e070e1a0f204984a127d58457c5e` (#7559). It adds execution evidence;
it changes no product source and grants no production eligibility.

The source contains the native readout/port stack with the producer-binding and
population-identity fixes (#7557), together with the separately reviewed router,
bundle, real-neural experiment and formatting stack (#7537). The composition
retains both parents. All 16,288 tracked files reconstructed the exact Git tree;
the raw commit object also matched its original commit SHA. Final formatting
left every tracked byte unchanged.

## Fresh checks

| Check | Result | Execution scope |
| --- | --- | --- |
| Original Neuron `just test` | 229 passed, 0 skipped, 0 retries | 150 exact source files in the documented Types/Infer-Core/Neuron projection; 27 selected package identities match the full original lockfile |
| Nine original Python router/bundle modules | 61 passed | Actual router fitting, append/merge, binding and budget controls; scripted Cell providers |
| Original tiny Circuit bundle test | 1 passed | Actual LoRA SGD, saved weights, two cold subprocess arms and a removed-edge causal control |
| Original shared-pool switching test | 1 passed | Actual tiny model, one base, exact A→B→A adapter identity and logits |
| Original shared-pool precision test | 1 passed | Actual BF16 base, F32 adapters, exact bytes and several independent tamper rejections |
| Original native-turn test | 1 passed | Scripted provider with real repository verification feedback; separately classified |
| Original strict Neuron Clippy | Passed | Tests linted with `-D warnings`; same component projection |
| Original scoped `just fix` | Passed | No component source changed |
| Original full `just fmt --all` and `just fmt-check` | Both passed | All five original formatter groups; zero tracked-byte changes |

The 61 Python tests comprise runtime 6, router 4, online router 5, moments 8,
router merge 9, online bundle 4, bundle merge 7, runtime binding 11 and controls 7.
The four later tests are distinct from those 61. The final 229 Neuron tests are
one complete component run, not a sum of overlapping earlier stage counts.

Tests ran before fix/format. No tests ran after either step. Subsequent checks
only verified tool versions, exact source bytes, identities and archive hashes.
The original cold-arm 90-second timeout, assertions and input fixtures were
unchanged. No failure was converted into a pass by retries, increased budgets,
skips or modified expected values.

## Runtime and reproduction boundaries

The Rust projection used Rust/Cargo/Clippy 1.96.0, Just 1.59.0 and nextest
0.9.152. It preserves the original profiles and lint tables. The unchanged
`hepta-joint-propose` entry plus its 13 original std-only modules provided the
actual child process, built with its separately recorded standalone manifest.
This does not establish a complete worker-host package build.

The new CPU runtime used Python 3.12.14, Torch 2.9.1+cpu, NumPy 2.2.6,
Transformers 4.57.3, PEFT 0.18.0, Tokenizers 0.22.1 and Safetensors 0.6.2.
Selected paths, exact 17-wheel metadata and tool identities are archived. The
runtime is not claimed to be a complete transitive environment closure or the
same environment as the earlier #7531 experiment. The parent Python command
used `-S`; original cold children inherit explicit `PYTHONPATH` and
`PYTHONNOUSERSITE`, without rewriting their original launch commands.

Full formatting used the original two separate Ruff locks: SDK 0.15.12 and
scripts 0.15.13, plus the repository-pinned Buildifier 8.5.1 through DotSlash.
No formatter or dependency rule was replaced with a permissive wrapper.

The archive includes exact component/helper/experiment sources, full tree index,
original and projected manifests/locks, executed commands and logs, runtime
provenance, final source checks and all internal member hashes. These are local
component checks, not a complete workspace build, Bazel/Windows/macOS execution,
or a substitute for hosted required checks. Producer lifecycle retains its
independent parent qualification; its entire suite was not rerun here.

## Preserved failures and limits

The initial raw-commit reconstruction failed its SHA assertion because the API
normalized the original timestamps. The corrected reconstruction recovered both
original `-0500` offsets and matched the exact raw commit SHA; source bytes never
changed. The initial failure is retained.

Separate hosted OAuth and SDK failures are retained with their actual tested
commits. The OAuth assertion concerns the rejected redirect endpoint's error URL.
The SDK job tested prospective merge
`cf52319a5d7559e52ad04f1ac5ab7ad4f49e735c`, not this integration. Cargo-deny log
retrieval still returned `Transport closed`; its cause is not inferred, and no
dependency exception or update was made here.

All neural examples are authored tiny CPU engineering fixtures. Passing them
does not establish unknown-task generalization, cross-user authorization,
retention outside the declared probes, owner adoption, settlement, useful-work
eligibility, automatic Circuit growth or a replacement for foundation-model BP.

## Archive

`integration-execution.tar.gz`: 1,743,828 bytes, 400 members, SHA-256
`f3cc50d2c689abfd5aac51b7ff4be61f1df060edb6ad963ebe0f4c9852843675`.
Every member listed by its internal `MANIFEST.json` was reread and verified.
