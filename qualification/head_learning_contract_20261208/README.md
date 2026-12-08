# Head learning contract: actual candidate publication and cold loading

This research caller connects `HeadLearningContractV1` to the existing signed artifact owner and pinned loader. It depends on the first-stage head-contract branch. The base source is main `494689d10dde0883f9140b9ed6c42f1c97833fac`.

## Actual boundary

`native_owner_probe.rs` uses the existing `LearningArtifactManifestV2.compatibility_digest` to carry the head contract digest. It checks encoder/generation/shape before preparing a candidate, preserves the original `CellHeadV1` numeric digest, and publishes a bounded JSON envelope through `LearningArtifactOwnerService::publish`. No artifact schema, production dependency, Cargo lock, or Bazel lock changes are required.

The consumer receives its expected contract from a separate caller input. It requires that digest to match the pinned manifest before `load_pinned_candidate` reads the actual stored bytes, then verifies the envelope, old numeric head digest, cell identity, encoder, generation and dimensions. Candidate contents cannot choose the expected contract. The checked constructor and consumer are called by this executable; they are not a default product loader.

`prepare` creates a fresh research signing key, signs the existing writer lease and CURRENT record, publishes the candidate, and checks exact retry. A separate `resume` process opens the owner using the independently reconstructed CURRENT floor, loads the actual snapshot/payload, and executes the actual `SharedEncoderOwnerV1` and `CellHeadV1` numerical forward. It then requires rejection for a different action order, encoder, generation, and a corrupted payload copy. The original published payload is not changed.

## Reproduce on Linux

From a checkout containing both stacked changes, with the repository toolchain and dependencies available:

```sh
python3 qualification/head_learning_contract_20261208/build_probe.py --workspace . --out /tmp/hepta-head-probe-build
/tmp/hepta-head-probe-build/native_owner_probe prepare /tmp/hepta-head-probe-run qualification/head_learning_contract_20261208/fixture.json
/tmp/hepta-head-probe-build/native_owner_probe resume /tmp/hepta-head-probe-run qualification/head_learning_contract_20261208/fixture.json
```

The run directory must be new for `prepare`. Keep its `synthetic-key.bin` private and outside version control and shared archives. It is generated from `/dev/urandom` and stored with mode 0600. No existing user key is read. The checked-in fixture contains only synthetic numeric inputs and public digest declarations. The build script links actual workspace rlibs with `rustc --extern`; it provides no substitute model implementation and adds no repository Cargo dependencies.

## Observed qualification

First-stage scoped Neuron tests passed 199/199 with zero skipped, and all six JSON merge cases matched their specified outcomes. This contract has a 64-feature bound. A separate unchanged-CellHead probe exercised 555 states with 2048-dimensional provided features; that is a different qualification and does not expand this contract's capacity.

For this second stage, `just test -p codex-hepta-learning-artifacts` passed 166/166; two existing ignored child workers are executed by their passing process-parent tests. The initial v1 harness omitted two existing workspace path patches and used registry copies. That run is superseded: v2 restored main's exact `curve25519-dalek-4.1.3` and `getrandom-0.2.17` patch sources, then reran the scoped tests and both processes. The final four-crate closure retained 47 lock packages, all matching main's name/version/source/checksum identities. Workspace shrinking and unrelated nextest selector removal are local qualification adaptations, not PR changes.

V2 published in process 1078486 and cold-loaded in process 1078571. Both synthetic cases matched every action logit, value, uncertainty and abstention; all four negative callers were rejected. `scope.json` records exact outputs, public digests, source hashes and bounds. `just fix -p codex-hepta-neuron -p codex-hepta-learning-artifacts` and original `just fmt` returned zero. Three unrelated Clippy rewrites in existing Neuron files were recorded and restored. Per AGENTS.md, tests were not rerun after final fix/format.

## Limits that remain open

`NOW=20`, the synthetic lease and synthetic trust root form a closed research clock and authority domain. They are not present-day production permission. Publication remains Candidate with `DENY_ALL`. The caller revalidates the current registry view, but does not hold a production FinalUse guard from that check through forward execution. It therefore demonstrates candidate persistence, cold loading and semantic/numeric binding only; it does not establish production evaluation authorization, selection, default installation, training improvement, or proof of useful work.

The feature driver consumes supplied features. This program does not train an encoder or solver. Objective/prior/normalization/units are declared identities; their scientific truth and data rights require the existing upstream owners and independent evidence. The fixture is an interoperability qualification, not a performance benchmark. Signed provenance and matched bytes do not prove teacher reliability or task benefit.
