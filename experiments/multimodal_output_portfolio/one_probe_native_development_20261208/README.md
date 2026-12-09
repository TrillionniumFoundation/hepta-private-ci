# One-probe: genuine two-decision Hepta episode, independent CPU qualification

This is a new development experiment, separate from the four original Kaggle finite-catalog tasks. The role of this run is to determine whether the one-probe rule can actually drive the sampled Hepta model while preserving the real state and its randomness. It does not test population utility, the value of optional planning, a learned policy or GPU throughput.

A pre-sealed single key uses the complete original hepta-17-32 checkpoint, including its policy head, and a catalog of 240 cases (231 distinct public classes). The ROG runtime was separately identified (Python 3.12.3, Torch 2.10 CPU). The old conditional policy has five legal content actions, a fixed two-decision boundary, and no selectable STOP. Its untrained critic is not used. Each proposal is simulated on a deep copy. The deployed action receives its own core stream on the unchanged live prefix. The synthetic posterior needed to score a trial is drawn from the registered finite law, never from the actual target of the final delivery. This does not provide a posterior oracle for arbitrary prompts.

| Decision | Candidate | Simulated bit | Independent fallback | Real action | Used / reserved planning primitives |
| --- | --- | --- | --- | --- | --- |
| 0 | shared | 1 | video | video | 3 / 8 |
| 1 | video | 1 | audio | audio | 2 / 2 |

There was one encoder call, three simulated core calls, two real core calls, two simulated four-media codec calls and one real four-media delivery. Four modalities were delivered although only two content-update actions were executed; action name is not the delivered modality manifest. The single delivered kernel score 0.1854138928 and reciprocal sample 0.8435872113 are one draw, not an estimate of policy superiority. Both decisions drew bit 1. No bit 0 or cap event was observed; no second episode was selected to pad coverage. All parameters and buffers were unchanged. The program measured 4.155 seconds wall / 2.777 seconds process CPU up to index construction, not full end-to-end service time.

The original host retained 1,550 files / 57,531,948 bytes. A separate run verified the complete set and file contents, 19 distinct owned streams and the real prefix chain without rerunning the model. Public artifacts here are the source, pre-science protocol and seal, result, and verification program and receipt. The original large tensor/media files remain on the execution host.

- [Algorithm and finite proof](../../../research/ndu_output_control_20261208/one_probe_inference/ONE_PROBE_OUTPUT_CHOICE.zh-CN.md)
- [Result](RESULT.json) and [original byte verification](VERIFIED_ORIGINAL.json)
- [Audit, training and interpretation](../../../research/ndu_output_control_20261208/RESEARCH_DECISION_AND_CURRENT_EVIDENCE.zh-CN.md)
