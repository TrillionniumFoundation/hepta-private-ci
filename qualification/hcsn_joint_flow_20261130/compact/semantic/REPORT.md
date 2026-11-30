# Retrieving unprovided human captions while preserving reverse top-K

On the same 128 COCO images with one supplied description each, the frozen bilateral editor retrieved another genuine description in its first five results on 1.30% of image/seed evaluations. A blind semantic reranker raised this to 10.16% while preserving every caption's original reverse top image, or to 4.69% while preserving its original reverse top five. The standard cubic control reached 11.72% and 5.21% respectively. The gain arises from using caption semantics together with a rank constraint. The financial response has no established advantage over the ordinary smooth controls in this experiment.

The mixed gallery contained 1,024 images and 5,125 candidate captions. The 128 requests were drawn from its first 512 images. The other 896 images, including all 512 images in a second panel, were excluded from semantic fitting and edit enrollment. The masked test endpoint removes each request's one supplied caption from the candidate list and asks if at least one other real caption of that image is in the first five. The additional test captions are encoded as any retrieval system must encode its corpus. Their image associations are never supplied to a blind scorer. This measures semantic transfer to an unseen caption of the same registered photo; it does not measure enrollment-free zero-shot learning on unrelated images.

| Method | Reverse ranks guaranteed | Other-caption R@5 | Difference vs bilateral in percentage points (paired 128-image bootstrap 95% interval) | Additional old-image top-choice flips |
| --- | --- | ---: | ---: | ---: |
| Parent / installed bilateral | — | 1.30% | — | 0 for the bilateral comparison |
| Equity semantic response | Top 1 | 10.16% | +8.85 [5.47, 12.50] | 0 / 2,688 |
| Squared response | Top 1 | 9.90% | +8.59 [5.47, 11.98] | 0 / 2,688 |
| Cubic smoothstep | Top 1 | 11.72% | +10.42 [7.03, 14.06] | 0 / 2,688 |
| Equity semantic response | Top 5 | 4.69% | +3.39 [1.56, 5.47] | 0 / 2,688 |
| Squared response | Top 5 | 4.43% | +3.12 [1.30, 5.21] | 0 / 2,688 |
| Cubic smoothstep | Top 5 | 5.21% | +3.91 [1.82, 6.25] | 0 / 2,688 |

Each row retains the bilateral editor's 375/384 strict hits on supplied targets. Among 2,688 old-image/seed queries the pre-existing bilateral editor itself differs from the original unedited parent on ten top choices. The new reranker adds zero. All 15,375 caption/seed combinations retained the chosen K scores, original order and full tie set at its boundary, including in float32 replay. When protecting only rank one, the equity policy changes the top-five image set of 2,341/13,455 old-caption/seed queries. The equity versus square paired difference was +0.26 percentage points for either K, with intervals of [−1.04, 1.56] and [−0.52, 1.04]. These are descriptive intervals on reused images after studying these panels before. They do not establish independent confirmatory evidence.

The per-seed equity results were 19/128, 5/128, 15/128 at K=1, and 9/128, 4/128, 5/128 at K=5. An explicitly labeled oracle uses associations for each request's other human descriptions and reaches 40.10% / 20.05%. It uses information unavailable at deployment. It is a diagnostic benchmark, not an analytical upper bound.

## Why the bound also protects previously unseen images

Let the installed bilateral head assign score $s(x,j)$ to image $x$ and candidate caption $j$. For a fixed set of 128 enrolled images, compute $u_j$ as the Kth largest of their original bilateral scores for caption $j$. This uses only the enrolled images, their supplied descriptions, and the candidate's own input. No other image identity, feature, label, rank or score is needed to compute this threshold. On any gallery containing all enrolled images, at least K immutable entries have scores greater than or equal to $u_j$.

Give a query activation $G(x)$ from the existing compact image neighborhoods, and select its associated request $a$. Distinct requests' supports are disjoint. Disable requests blocked by the original text collision policy. Let $b_{aj}$ be a bounded, nonnegative gate on the blind semantic similarity between that request and the candidate. Let $r=(u_j-s(x,j))_+$. Leave the baseline score when $r=0$. Otherwise compute

$$
s'(x,j)=s(x,j)+0.99r\left[1-\exp\{-\lambda G(x)b_{aj}/r\}\right].
$$

For an input below $u_j$ the score remains strictly below $u_j$. All inputs at or above $u_j$ keep their exact scores. Consequently an image that originally occupied any top-K position cannot move, and an image below the original cutoff cannot enter. This holds when an arbitrary set of new images is added to the original anchors. Old queries whose compact image support is zero retain their whole score row. Queries inside the supports can change their image-to-text ranks. The implementation also caps the edited score at the largest float32 number strictly below the anchor threshold. The guarantee assumes a fixed score definition and frozen weights, the stated anchor set remains present, and candidate-specific thresholds use those same base scores. Deleting anchors or changing weights requires updating the threshold. The positive-part branch is continuous; derivatives at score or rank ties need separate treatment.

This is an additional, candidate-dependent reranker. Its outputs are not the cosine of the unchanged pair of tower embeddings. In particular, a nearest-neighbor index over the old tower embeddings generally cannot return its exact updated image-to-text ranks without additional candidate scoring. It leaves the original encoder parameters fixed.

## What was learned and what remained hidden

Hash-split the 2,048 original training images into disjoint sets of 1,024 for representation fitting and 1,024 for calibration. Construct 128 proxy requests in the latter part. The first split provides inverse document frequencies, a 64-dimensional same-image caption SVD, and a ridge prediction of that semantic representation from a frozen 32-dimensional image code. Choose between lexical TF-IDF and a mixture of lexical similarity (0.50), text-code similarity (0.35), and image-predicted text similarity (0.15). Tokens equal to a supplied transcript get zero semantic promotion. Tune the gates, scale and threshold only on the training calibration panel, requiring no strict-target loss and at most 5% additional old-image top-choice changes. The stored local choices were sealed before evaluating the local policy on the mixed gallery. The parent encoder had already trained on the calibration corpus. Earlier experiments and the affine precursor had already exposed this mixed gallery's outcomes; a future image-independent confirmation remains open.

The affine precursor gives a bound on the *whole* reverse ordering. Add a uni-directional bias per caption, shared by all images. It admits an exact unit-vector lift and is representable by two separate towers. With 5% or 20% old-image budgets the held alternate-caption result is unchanged at 1.30%. With the unrestricted equity policy it reaches 2.08%, while 782/2,688 extra old image queries change first choice. The stronger transfer reported above exploits the freedom below K and local image addressing. The reduced guarantee is measurable.

## Cost and two independent replays

Building the per-caption cache costs comparisons of A=128 enrolled keys with M=5,125 captions. It retains A×M semantic promotion values (5,248,000 bytes in the tested float64 implementation) and 41,000 bytes for the threshold and float32 predecessor. Image-key gate probing costs order $Q\times2A\times d$ for Q images and d=32 key coordinates. Only L active image rows evaluate the nonlinearity, costing order $L M$ on top of the baseline dot-product stage. This straightforward implementation also copies the dense Q×M score matrix, here 20,992,000 bytes. Worst case L=Q, even though distinct request supports are disjoint: many queries can individually belong to an active support. The actual L was 133, 127 and 128 of 1,024 images. A candidate-only list changes both the work and the retrieval question. No sparse ANN acceleration was measured.

For equity at K=5, one-thread CPU medians across the three checkpoints were 40.2 ms for additional gallery preparation, 9.8 ms for the baseline dense score multiplication, and 57.1 ms for the additional complete rerank. The per-seed reranking medians ranged from 39.4 to 204.3 ms on the shared host. Baseline caption and image encoding took about 1.95 s and 0.28 s. At K=1 the corresponding preparation, baseline score, and extra rerank medians were 47.3, 11.0, and 50.1 ms. These costs describe a frozen retrieval update and scoring pass. The reranker increases inference cost; it makes no end-to-end training-speed claim.

`cold_inference.py` exposes `ProtectedSemanticRetrieval`. The public methods take only the enrolled image descriptors, supplied token rows, candidate tokens, and later the queried image descriptors. The cold replay enters through the real original image and text towers, checks all per-image semantic outcomes, the old choices, and every actual top-K score/tie set for all three model seeds and three gate families. The guarantees were also checked on the anchor-only gallery and on the original anchors augmented by the 512 second-panel images. The offline packet supplies only the original hidden readout keys and padded input tokens. Its owner labels are stored in a physically separate scoring file. A second implementation rebuilt scores, checked 2,304 request-level outcomes (three seeds × three gates × two K values × 128 requests) and verified them exactly.

## Reproduction and inputs

Python with NumPy, SciPy, scikit-learn, threadpoolctl and PyTorch suffices. COMPACT below denotes the existing `qualification/hcsn_joint_flow_20261130/compact` repository directory. The repository also supplies its sibling upstream COCO implementation and the frozen base `checkpoints.pt`. Their exact input SHA-256 values and the required compact array digests are in `packet_binding.json`. The original input-gallery hashes are preserved there. The input packet contains 32-dimensional internal image readout keys, tokenized COCO annotations and the IDs of the explicitly supplied edits; it has no JPEGs or other image pixels. COCO Consortium caption annotations are reused/modified as token rows and composition labels under CC BY 4.0. [COCO](https://cocodataset.org/) · [Terms and annotation license](https://cocodataset.org/dataset/termsofuse.htm)

To replay the held local result in a fresh checkout without a COCO data cache:

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python replay_packet.py replay "$COMPACT"
```

This route reads `replay_packet.py`, `study.py`, `blind_gallery_inputs.npz`, `held_owners.npz`, `packet_binding.json`, `semantic_state.npz`, `calibration_seal.json`, `local_calibration_seal.json`, and `local_held_results.json`, in addition to the repository's original compact/base towers. `packet_replay.json` records the checks. The exact annotation identities are in the input packet. The current gallery was never used as the calibration panel.

To recreate the models and generator results from the full original prepared COCO root (including `working/train_dev.npz`, `working/cohort.npz`, `working/external_512.npz`, `working/price-17/seal.json`, and `direct/external_source.json`):

```sh
python study.py fit "$COCO_ROOT" "$COMPACT"
python study.py eval "$COCO_ROOT" "$COMPACT"
python local_rank.py fit "$COCO_ROOT" "$COMPACT"
python local_rank.py eval "$COCO_ROOT" "$COMPACT"
python cold_inference.py "$COCO_ROOT" "$COMPACT"
python replay_packet.py pack "$COMPACT" --coco "$COCO_ROOT"
```

`PROTOCOL.md` and `LOCAL_PROTOCOL.md` describe the two designs and their chronology. `held_results.json` and `local_held_results.json` contain the complete per-request and per-seed scores. `cold_results.json` includes timing and ordinary-entry-point validation. The finite-gallery reverse-rank guarantee holds independently of the empirical bootstrap intervals.
