# Real Rust CellHead / native HIA boundary

This frozen experiment follows the bounded Q24 study in [#7711](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7711). That study used a Python transcription of Rust arithmetic. This stage executes the original Rust codec and evaluation implementation against freshly compiled native HIA on the same canonical three-dimensional fixture artifacts.

## Fixed source identities

- Rust subject: [#7708 head a8e9eebbdf37ce9c2d6f0edd4b23f7f536f395b9](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8e9eebbdf37ce9c2d6f0edd4b23f7f536f395b9). The original crate implementations are unchanged; a research example is copied into the isolated checkout for Cargo to build.
- Fixtures and corrected lowering: [844f2272620510b06f08fdc9d5551bb8a65e6fc9](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/844f2272620510b06f08fdc9d5551bb8a65e6fc9/qualification/hia-cell-q24-20261130), including the generation lower-bound fix. Their previous execution is not counted as this run.
- HIA source: [Hepta f33d8da316de8fdf27b504371f1a5310997ff548](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548), the source pinned by Chain candidate #949. This uses its explicit direct machine emitter and native child runner; it is separate from the installed MCP backend and from the selfhost compiler.

## Acceptance and scope

The two original fixtures produce 13 complete Rust head results, containing 51 scalars. The exact same canonical artifact bytes must cold-load through the real `CellHeadArtifactV1`. Each valid input passes the original `SharedEncoderOwnerV1` with an explicit identity-feature fixture, then `CellHeadV1::evaluate`. Fresh HIA scalar returns must match all Rust values. Input, feature, action-digest and abstention relationships are checked as well.

Seven fixed invalid numeric cases must be rejected by the original Rust boundary and terminate the HIA native child with its trap. Four encoder/generation/cell/width substitutions must be rejected by both the real Rust head and the research HIA host binding. Four malformed canonical artifacts, including generation zero with a recomputed digest, must be rejected by both the original Rust codec and the bounded research ingress. The ingress is limited to the qualified research subset; it does not replace the full Rust codec.

Cold-call measurements and five repeated measured calls are retained separately. Rust performs the complete head-owner path; HIA exposes individual scalar functions through ctypes. Their timings have different scopes and must not be presented as a training or execution speedup. Cargo dependency/build/link costs, HIA fetch/build/link costs, subprocess costs, cold codec and encoder/evaluate costs are retained. The Actions job timestamps also include checkout and toolchain setup; they must accompany any later total-cost report.

No learned encoder, trained head, final dataset, online training, CellUpdatePlan, Circuit owner, runtime adoption, reward, or foundation-model result is exercised. A passing finite fixture is not a general equivalence proof, and the public independent HIA proof profile does not cover these signed multiinput functions.

## Running

The pull-request workflow checks out all pinned sources, installs the pinned Rust toolchain, builds the original crate, executes the frozen protocol, runs the crate's tests through `just test`, and runs `just fmt` after execution. Every report, failure and command log is uploaded. A formatting failure remains a separate reported gate; the runner never silently relaxes semantic acceptance. No workflow modifies a repository branch or grants adoption authority.

For a manual run, use Linux x86-64, Python 3.11+, Rust 1.96.0, GNU ld, Git, just and cargo-nextest. Prepare two independent checkouts at the subject and prior commits, then run from this directory:

```sh
python3 -B run_boundary.py --subject /absolute/subject --prior /absolute/prior --output /new/output
```

The output path must not exist. GitHub does not store compiled models; raw temporary native artifacts are retained only as run evidence with exact hashes. The source is separated into the Rust caller, a small canonical-ingress helper, and the execution driver so their ownership and trust boundaries can be reviewed independently.

## Current execution status

Protocol and caller are frozen before the first cross-runtime run. A source-only preflight parsed both Python programs successfully on ai395; that host had no rustfmt in PATH. That preflight did not compile Rust or run native HIA. Actual success is established only by the ensuing workflow receipts, never by this README.
