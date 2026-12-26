# External transfer of a specific proposed split

The 8 by 8 optical digits study suggests opposite net value of buying the
second view at maximum vote six. Its labels have already been used. Freeze
a separate study before loading MNIST arrays. The new task has 28 by 28
raw unsigned pixels. Use the four half-image masks in writers.py at this
size with exactly 392 observed pixels and the same price of 7/98 per
additional half. Pixel counts and operation counts are separate costs.
Do not tune on the new test set. No model or label from optical digits
enters the new nearest-neighbor engine. Transfer only the following policies.

Use the official 60,000 / 10,000 MNIST ordering from the Keras public
mnist.npz archive. Use the first 800 training rows as exemplars. Vote
by squared Euclidean distance with stable exemplar-index tie breaks, seven
neighbors, identical for each method. Use the next 500 training examples
for the calibration controls only. Hold out all 10,000 test rows, with
one decision for each of top, bottom, left and checkerboard observed.
Use the same half-Brier loss, exact integer units, and query bill as in
views.py. Compute every test action from early views before scoring
against test labels. Full-information audit separately computes one
full classifier per test image. No future true class enters a policy.

* Source rule A buys for top votes up to (6,5,5,5) by view.
* Proposed split B buys up to (6,6,5,5), changing only bottom at six votes.
* Compare pooled (5,5,5,5), always buy and always stop, plus fitted per-view
  vote thresholds and the stronger of the eight source policy types selected
  on the new 300/200 training split and then refitted on 500. The 800
  exemplars are shared. Do not calibrate B on MNIST.
* The only primary comparison is mean paid loss A minus B, equal weight
  by image and view. Count positive/negative/tied images and compute the
  paired descriptive normal 95% interval across 10,000 original images.
  A positive lower endpoint would support this directional split on
  the new distribution. Separately report regret to every control.
  No automatic adoption even after success. Compare native and independent
  host decisions. Describe the signs of the empirical net benefit at six in
  all four views as diagnostics, never use them to reroute these same images.
* Use exact integer validation of a deterministic subset of floating-point
  distance products. Report the input digests and do not copy the dataset
  or labels into Git. This is a fresh comparison within this project and
  cannot establish independence of MNIST writers or general agent superiority.
