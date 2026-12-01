# Three-view Flickr8k retrieval using a frozen recurrent free-boundary cell

Fix this design before applying the new feature maps to the historical held-out
panel. Original results on these test photographs are already known from other
encoders; this is a new paired analysis of an existing test set. No parameters
or hyperparameters in this protocol are selected by inspecting these new results.

Use the exact authenticated raw carrier and panel hashes in linear_cca.py.
All fits use images 0--5999, repeated for their five matched speech and text
descriptions in index order (30,000 training triples). Photos 6000--6999
are unused. Score the 1,000 photos at 7000--7999 and all their 5,000 descriptions
in each modality. For each of seeds 1543,1559,1571, freeze a separate Gaussian
projection to 16 units per modality, with entries N(0,1/input width). Project
eight ordered input frames after per-input-coordinate standardization using the
training frames of that modality only. All three arms share the exact projections.

For a unit let s0=0.3. At frame t compute its signed log distance
m=clip(0.65*s_(t-1)+0.35*(0.30+0.80*tanh(projection_t)),-0.6,1.5).
The common wall is zero in these log-distance coordinates. The original native
equity E is zero in the stopping region. Credit loss L equals the otherwise
identical nondefaultable finite-maturity bond price minus native bond price,
extended by constant recovery when m<=0. Let A=E(m)/E(1) and B=L(m)/L(0).
Freeze the Table I He--Xiong parameters in he_xiong_reference.py. Use a
2,049-knot cubic cache on the positive interval only. Independently check
raw and normalized errors at all midpoints plus 1,024 uniform probe points.
Report wall incidence, cache error, and training and scoring times.

- Native price arm sends s=m+0.15*(A-B).
- Dormant-price arm sends s=m.
- Generic smooth arm sends s=m+0.15*(a-b), where
  a=(softplus(4m)-log(2))/(softplus(4)-log(2)) and b=2*sigmoid(-4m).
  This finite-slope smooth competitor has a(0)=0, a(1)=1, b(0)=1.
- At every frame all arms send 16 continuous values. All eight frames are
  concatenated in chronological order, giving 128 columns per modality.
- Fit the same 16-dimensional regularized multiset CCA as the full raw control:
  standardize features, ridge-whiten each view, then eigendecompose the pooled
  train covariance. Trainable weights are the three CCA output maps.
- Use the same independent gallery ordering, multi-positive semantics, six
  retrieval directions, 0.15 softmax temperature, and per-photograph aggregation
  as linear_cca.py. Report R@1, R@10, MRR and NLL for every arm and direction.
- Freeze and save all fitted parameters and hashes before calling any held-out
  scoring method. Keep per-photo errors. Primary comparisons are native minus
  dormant and native minus generic, using a fixed-seed paired photo bootstrap
  over the original 1,000 photo clusters and averaging the three fixed seeds.
  Report marginal 95% intervals. The raw CCA and historical million-parameter
  BP, LIF and attention endpoints provide reference scores.

This is a deterministic recurrent compressor with a signed margin packet. It
makes no stochastic spike-time draw. The recurrence, pressure coefficient,
input projection and financial parameters are frozen; no hidden visual feature
or text feature is learned from task labels. There is no backward pass.
