# Native ridge producer: isolated build protocol V1

This is a compile-only gate. Before independent approval, only metadata preparation is performed. No test, model, prediction, solver, old control or produced binary is executed.

Native inputs are the complete hepta-neuron, hepta-types and hepta-infer-core directories at 08e013ee3bb077a906c60fa9c4798ada5dadbebc. The seven Rust producer files and two unchanged shared files are pinned to aa0dbca8513af19d8ca76034e81e71a8abe8548c, after the accepted source-recipe V2 amendment and normal scoped just fmt. Existing three-operation parsers and owner controls remain unchanged.

## Source and dependency preparation

prepare_leaf_v1.py copies exact ordinary Git blobs into a fresh leaf. Original manifests are retained; only the leaf neuron Cargo.toml receives one explicitly recorded binary registration. Repository Cargo manifests and locks do not change.

The workspace template SHA is 1b057473fda5d0c4ab14e989ab62915ad4fcba603b662fec0e4002021af051e2. The 27-package lock SHA is 34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d. Preparation checks inherited package/lint/profile/dependency declarations and every source/version/checksum and normalized resolved edge against the original full lock. This is package-graph equality, not feature or binary equivalence to another workspace.

The original natural wait4 helper is copied from 36c67d771996091d5a9f3251a7ed8774c0dc7408, SHA e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75. It retains exact owned PID, wait4 status/resource use, raw logs, infrastructure errors and unresolved children. It never sends signals, retries, or substitutes Popen.poll/wait.

## Single compiler command

In the new leaf codex-rs directory:

```text
/opt/homebrew/opt/rustup/bin/cargo build --offline --locked --release -p codex-hepta-neuron --bin hepta-memory-ridge-producer
```

COMPILE_PLAN.json and INVOKE.json freeze exact paths, argv, environment and source bytes. The installed 1.96.0 toolchain uses a new target, two jobs, no incremental compilation and no injected Rust flags or wrappers. Actual launcher, resolved Cargo and rustc bytes are checked before and after.

Inner 600-second and outer 1800-second budgets are observation gates: excess records failure and waits naturally. They never cancel Rust, extend a budget into success or cause a retry. The host launcher's administrative ceiling is separately declared. Any launch/compiler/collection/source/tool/persistence failure remains in the original output; no automatic recovery is authorized.

## Acceptance and cost

BUILD/PIN requires actual exit zero, confirmed owned termination and receipt retention, no infrastructure error, identical source/lock bytes and unchanged pinned tools. An early Cargo success cannot conceal a later source/tool failure. The independent producer BuildPin reader requires the complete final success.

The outer owned-wrapper cost includes its setup, source checks, Cargo lock wait, compilation, binary verification, BUILD/PIN persistence and return. Cargo and wrapper measurements are nested and must not be added as independent CPU. Driver overhead is separately marked partial because its sample precedes FINISH persistence. Metadata preparation cost is retained separately. None is a training-speed or model comparison.

## Separate bridge gate

The following independently frozen bridge will use fresh owner entry, one actual producer, and the same owner's stage/adopt/subsequent use: 26 explicit native APIs, six predictions, one fresh solve, four actual host-pair calls. Both build identities require explicit keys in the same registries. Actual frontier remains in Request, PRELABEL bytes, observed-source binding, final receipt and original Snapshot CAS. Only actual Candidate.artifact bytes may enter stage. This build protocol authorizes none of those model calls.
