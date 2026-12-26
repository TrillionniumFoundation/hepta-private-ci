# Precommit for a new two-generation consumer on Fashion-MNIST

No sample or label from this corpus has been used in this continuation. Keep the
entire experiment independent of the terminated V4. Only use the canonical public
Fashion-MNIST IDX files with published MD5 identifiers below as dataset version
labels, plus SHA-256 receipts on the actual files. No uploads of images or labels.

| gzip | version |
|---|---|
| train-images-idx3-ubyte.gz | 8d4fb7e6c68d591d4c3dfef9ec88bf0d |
| train-labels-idx1-ubyte.gz | 25c81989df183df01b3e8a0aad5dffbe |
| t10k-images-idx3-ubyte.gz | bef4ecab320f06d8554ea6380940ec79 |
| t10k-labels-idx1-ubyte.gz | bb300cfdad3c16e7a12a480ee83cd310 |

Use the existing exact integer-distance seven-neighbor classifier with training
images [0,800) as fixed exemplars. Cheap views are top half, bottom half, left
half and checkerboard. The primary cost is the sum of the squared error of vote
counts against seven times the true one-hot class, plus 7 per full-view purchase.
Lower wins. Report units divided by 98. Ties in predicted class go to the lowest
label. Only the cheap view and price are visible when requesting the full view.

* Two sequential training blocks A use [800,2848) and [26848,28896). B streams
  use [2848,26848) and [28896,52896). One view per image on A and B, assigned by
  NumPy default_rng(6122424).integers(4,size=52896) indexed by original training
  id. Use all outcomes on each A. Do not train on B, on the remaining train ids,
  or on any C data. Do not pool examples between generations for the new proposal.
* Start at the previous source voting rule with cutoffs [6,5,5,5]. In generation
  one propose the per-view cutoff maximizing saved cost on A among 0..7. Resolve
  ties by fewer purchases. In generation two propose a table by view, vote maximum
  and cheap predicted class. Shrink each local mean gross benefit to the mean of
  other classes at the same view and vote maximum with weight 16, then buy iff the
  new predicted benefit exceeds 7. Use zero for an absent prior. These two
  proposal families are fixed by the investigator. The actual selected parent,
  including a retained parent, must flow to the next generation. This tests the
  adoption path, not a self-invented optimizer.
* Evaluate the proposal against the actual parent in order on fresh B only at
  disagreements. Maximum 4,096 full views and 24,000 cheap cases per generation.
  Compute both signs of the paired advantage divided by 105 with five native
  Q32 wealth coordinates (bets 1, 2, 4, 8, 12 over 16). After each step round
  down and cap each coordinate at 200 times its initial value. Stop when the
  average reaches 40 for the proposal (adopt) or for the parent (reject).
  Any tie, exhausted data, identical decisions or insufficient evidence retains
  the parent. Keep the full original cost of A, the observations actually used
  on B, and the B prefix endpoints. The interpretation as a probability bound
  requires independent observations from the conditional population. Benchmark
  file order itself supplies no independence guarantee.
* Freeze each selected generation's table, parent digest, proposal and B result
  before access to C labels. Reopen in fresh processes. C contains all 10,000
  test images under all four masks, clustered by image. First run the deployed
  policy reading only bought full views. In a distinct paired audit use all full
  views to score the frozen source, both selected generations, both unconditional
  proposals, never, always, per-view cutoffs fit on A2, pooled cutoff fit on A2,
  and per-view cutoffs fit on the union of the two A blocks. Freeze each audit
  arm's cheap action vector before revealing C outcomes. Verify deployed and
  audit decisions and costs by digest. Repeat cold use without training.
* Main estimands are current minus previous cost for each generation and final
  minus each strong cutoff on C. Report image-paired mean and 3 SE, price-adjusted
  differences charging the actual A+B full reads to 40,000 decisions, and the
  break-even deployment horizon where it exists. Training baselines pay for
  their own A reads. State improvement only if the upper 3 SE endpoint is
  below zero after charges for **both** generations and all strong cutoffs.
  Keep all negative or inconclusive outcomes. Deployment fees exclude wall
  time and the extra full-information audit, which must be reported separately.
