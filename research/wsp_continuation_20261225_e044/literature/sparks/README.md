# Sparks experiment 4: numeric artifact reconstruction

Upstream: [RikiyaT/lm_understand-logs, exp4_fix_car](https://github.com/RikiyaT/lm_understand-logs/tree/main/exp4_fix_car), accompanying [the authors' weight-space programming report](https://rikiyat.github.io/blog/weight-space-programming/). Attribution and the upstream CC BY 4.0 / MIT licensing notice are preserved in `UPSTREAM_LICENSE.txt`.

The verifier independently parses the displayed rounded actor and applies the 51 released edit statements with a restricted AST interpreter. It does not execute arbitrary response code, fit parameters, rerun Kinetix, or evaluate an environment reward.

## Measured scope

- All 14 tensors have the same dtype, shape and numerical values as the official edited actor.
- Relative to the **rounded prompt actor**, the edit changes 6,073 of 171,664 numerical coordinates (3.5377248579%). The relative Frobenius change is 25.6560791806.
- Byte identity fails: 3,145 zero entries have different IEEE sign bits. The released prompt contains no negative-zero lexemes from which those signs could be recovered. The verifier does not copy signs from the reference output to manufacture a byte match.
- The authors' 1,024-episode success result is explicitly marked as author-reported and not independently rerun here.

The initial numerical comparison used `numpy.array_equal` and was incorrectly described in an intermediate note as bit-exact. Publication qualification caught this distinction. The published result now has separate numerical and byte-identity fields and records the signed-zero differences. This correction does not change the numerical edit count or norm calculation. Downloaded input-file Git blob verification is separate from reconstructed tensor equality.

## Inputs and reproduction

Model NPZ files and full prompt/answer text are deliberately not bundled here. `SOURCE_MANIFEST.json` supplies their official URLs and expected Git blob identities. Acquire the authorized release inputs and place them beside the script under these names:

| Local input name | Manifest source |
|---|---|
| `prompt.txt` | `runs/oneshot_repair/reply/prompt.txt` |
| `answer.md` | `runs/oneshot_repair/reply/answer.md` |
| `edited_actor.npz` | `networks/edited_actor.npz` |
| `ppo_final_seed0.npz` | `networks/ppo_final_seed0.npz` |
| `authors_oneshot_result.json` | `eval/oneshot_result.json` |

After matching input identities, run `python reconstruct_sparks_car.py`. Its success criterion is numerical reconstruction plus matching author edit counts; the byte qualification is reported separately. `sparks_car_reconstruction_result.json` is the executed corrected result, and `sparks_bitwise_qualification.json` documents the additional byte audit. No model quality or real-world control claim follows from this check alone.
