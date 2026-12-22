# Exact Linux handoff for the main/research combination

Combined repository tree: ee850c3f8d29da5bac7260d9399b173acfb3f6f8.
Codex subtree: 0040786aab89b22d17cdd5331437fe5abdd838ad.
Full 13,585-entry manifest SHA256: c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3.
Cargo.lock SHA256: 6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c.

Extract the exact source archive into a new isolated source directory. It is a Git tree export, not a claim of original repository ancestry. Verify every manifest path, type, mode and SHA/Git blob before building. Do not substitute either original 69be alone, unformatted R2, or the pre-learned-abstain Circuit fixture.

Use exact Rust 1.96.0 with rustfmt and clippy, the normal repository just/Nextest entry, an isolated Linux CARGO_TARGET_DIR, and --locked --offline. Do not mutate Cargo.lock. The 69-file main preview changes no Cargo.toml or lock dependency constraints. The full registry+Git lock inventory is provided for checking actual cache coverage; target-specific dependency availability still needs a real Linux check.

The existing Linux source-closure environment previously had Rust 1.96 and a large exact cache. It was not considered a Linux PASS: the old R2 attempts were cancelled by the service, with no established cause. This is a new combination and a new test scope, not recycling those cancelled results.

Important actual module names: neuron_microbatch::feature_control_v2, neuron_microbatch::feature_plan_v2, neuron_microbatch::sequence_host_v2 (including Cell bridge), sequence_reader_provider_v1, sequence_reader_artifact_v1, final_use_authorizer. A filename-based neuron_feature regex does not select all those tests.

Core Linux-specific functional command:
just test -p codex-hepta-infer-worker-host --lib -E 'test(/(neuron_microbatch|sequence_reader|final_use)/)' --locked --offline --test-threads 2 -- --nocapture

This selection also includes an existing physical Agentd/App Server test. It requires a real source-built Codex CLI, not a Rust test harness. Build it normally with cargo build -p codex-cli --bin codex --locked --offline using this exact source/target; record the compiler artifact and binary SHA. The test supports HEPTA_COGNITIVE_TEST_CODEX_EXE, or resolves the same target/debug/codex via its normal Cargo helper.

SequenceReaderRuntimeV1 is deliberately Linux-only: it observes /proc/self/exe and /proc/self/status. On macOS the provider bootstrap rejection passes; that does not execute the Linux success path. Do not weaken the platform check to make the test run.

The 11-command full Mac combination matrix/spec are in the parent handoff directory. Root will define the additional Linux scope; at minimum preserve native route and real restore/Circuit gates if used to qualify that Linux combination. Count ignored A/B child helpers exactly; their actual parent-spawned executions are separate evidence.

The previous 26-file research-only final-delivery-v2 archive is frozen and remains unchanged. This handoff has no claim that the new combination is already fully qualified.
