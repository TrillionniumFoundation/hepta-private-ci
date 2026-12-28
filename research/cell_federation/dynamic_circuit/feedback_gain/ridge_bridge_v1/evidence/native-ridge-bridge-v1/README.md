# Native ridge → feedback-owner bridge: original evidence

One registered synthetic B01 passed on its first execution. The actual Rust ridge
proposal returned Candidate bytes; the same continuing owner admitted and adopted
them, then actually read that Candidate in its next logical transition.
This establishes the finite training-to-adoption-to-use path.

It does not establish user-trajectory learning, held-out utility, reward eligibility,
foundation-model growth, convergence after two transitions, or a speed advantage
over backpropagation. No counterfactual model call or old control replay was added.

## Actual execution

Actual job: 1a2bee6fe16-49c7-dcd6. Qualification PID: 89648.
Frozen bridge source: bac621b9d4d2be83f07deeb62d3a40a4b3da55a3.
Protocol V2 only accounts for the final seal as a fifth public owner action; V1
remains retained. All 614 bound inputs were unchanged. Actual Rust PIDs were
89660, 89676, 89692, 89696, and 89698. There were no retries or unknown tails.

| Explicit operation | Requests | Completed returns |
| --- | ---: | ---: |
| artifact_from_bytes | 7 | 7 |
| port_from_bytes | 6 | 6 |
| feedback_gain | 3 | 3 |
| head_edit_bound | 1 | 1 |
| raw_predict_q12 | 6 | 6 |
| ridge_new | 1 | 1 |
| ridge_observe | 1 | 1 |
| ridge_propose | 1 | 1 |
| **Native public API total** | **26** | **26** |
| Host Cell pair evaluation | 4 | 4 |
| Read-only risk-prefix observation | 9 | 9 |

The one fresh ridge solve follows from the accepted source-bound FnOnce proposal
path; it is not independently instrumented release-mode solve telemetry. Internal
feature/guard work remains included in complete command cost. Risk-prefix reads
neither reserve nor reset trials. Two transitions and four publication marks
(entry, stage metadata, two transitions) occurred. The seal did not publish again.

## Actual candidate and clocks

S = 4096 and Q = S² = 16777216. The native prelabel was persisted before revealing
the public synthetic label. Actual lambda_raw = Q, observation weight = 1 and
head-0 target raw logit = Q. Native returned head-0 words [4092, 2]; the expected
oracle was never substituted for returned Candidate bytes. Original objective
36Q became candidate data 4Q plus anchor 8Q, total 12Q.

Source/Candidate bytes, receipt, original Snapshot and recipe were matched.
Both access-build keys share the producer recipe. Actual selected raw bound 4S
gave full-map drift numerator 49152, hence 192/Q within the registered 200/Q.
The same-corner witness proves this specified map changes, not its fixed point
or utility.

The first transition used q = 0, Cq = 0, then published the Candidate at prefix
49152. The next used q = 1, Cq = 49152 and actually invoked the Candidate.
First read ages were all zero. Second ages were:

- values: [0, 1, 0, 1, 0, 1, 0, 1];
- features: [1, 0, 1, 0, 1, 0, 1, 0];
- memory: [0, 1, 1, 0, 0, 1, 1, 0].

Final Q24 state was [6863998, 9697306, 7013469, 9569243, 6721448, 9419454,
6490040, 9245901]. Latest records retain q = [0, 0, 1, 1] and prefixes
[0, 0, 49152, 49152]. Both source models remain in state-influence lineage.
Two transitions are not a convergence experiment.

## Costs and independent readback

Exact owned qualification wall time was 1,394,456,583 ns; user CPU
0.18844899999999998 s, system CPU 0.093667 s, raw host wait4 maximum RSS 42958848.
RSS units remain unnormalized. Compilation, setup, freezing and sealing have
separate receipts. Nested costs are not disjoint addends or a speed comparison.

Posthoc verification read 162 run files, 88 native records, five PIDs, all API
pairs and states, plus 384 integer gain-row inequalities and three objective
identities. It made no project imports, model/Cell/solve calls or risk reads.
Root preflight and runtime independent static/actual readbacks are included.

## Archive and restoration

The adjacent INDEX.json binds HCSN_NATIVE_RIDGE_FEEDBACK_BRIDGE_V1.zip.
Its ARCHIVE_MANIFEST.json has original_members rows with path, original_path,
bytes and sha256. Verify each archive member against those fields.

freeze/SOURCES.zip is the unchanged original package. Its 619 members contain
73 project Git blobs, 527 compiled leaf inputs, both executable binaries, build
pins and remaining bound inputs. Its own manifest provides the inner mapping.
Raw source trees are embedded once, not duplicated outside that archive.
Original source ZIP SHA256:
33351ed58d52481e4e0c7e3fc046f0a83b2fb497440672fa16642c22a60be5da.

ZIP/JSON readers suffice for inspection. Absolute paths record provenance, not
portability of executable commands. Replay would be a new execution.

Both preparation failures remain: a sparse-omitted justfile blocked initial
formatting, and the first outer-source diff check found an extra final blank
line. Original diagnostics, bounded recoveries and all later commits are
included. Neither failed preparation ran a model or numerical control.

## Source commits

The five bridge commits, in dependency order:

1. 0c0917aec61cbbacf890b41d215ad0319b52ff61
2. 5f0b40416e841295130b6103d9c6ca505200f1bd
3. e70821d9f93223b569390601f4f6c89c3bc1764e
4. 75ae666b094c66c20cd6cb6283e3d55513369fc8
5. bac621b9d4d2be83f07deeb62d3a40a4b3da55a3

Producer numerical/interface sources remain identical to
aa0dbca8513af19d8ca76034e81e71a8abe8548c. Both actual build pins and their distinct
source provenance remain. No unrelated combined repository tree was retested.
