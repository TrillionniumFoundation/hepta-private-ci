# Transfer an improver, crossing two independently recomputed classifier bases

This study tests the earlier synthetic improver result on a new real corpus.
No new output is allowed to revise the program or the evaluation settings.

**Target**. Predict the probability that the seven-nearest-neighbor top class is
correct, using only cheap information at prediction. Loss is squared binary
probability error. This tests calibration of correctness, not image-generation
quality, recognition accuracy or deployment in the default daemon.

**Tasks**. Use the known MNIST and Fashion-MNIST training files as meta-development
corpora. Each corpus uses its own first 800 training images as exemplars. Starting
at 800, twenty disjoint blocks have 512 local calibration examples followed by
2,048 future evaluation examples. Evaluate every method on both bases. Base A
uses 784 pixels. Base B uses sums over nonoverlapping 2x2 blocks on the same
image. Apply one of full, top half, bottom half or left half at the corresponding
resolution. Within each partition assign masks by row number modulo four. Seven
neighbors minimize exact squared distances with exemplar-index tie-break. The
lowest class wins ties. Both bases use the same votes and inputs for all methods
on that base. No test files of either development corpus enter this study.

**Improver**. A program has grouping rule, pseudo-count index and proposal
stride. Options group by (1) maximum vote alone, (2) view and maximum, or
(3) view, maximum and predicted class. A program maps 512 local observations to
a fresh table. Unobserved groups retain the raw maximum divided by seven.
Other groups shrink the empirical success fraction to that raw prior. Use the
actual HIA credit step on Q22 integers. Pseudo-count grid is
[0,1,2,4,8,16,32,64,128,256,512,1024,2048,4096]. The initial rule is grouped by
view and maximum with pseudo-count 128, stride 3. For each generation propose
all three groupings at the parent's index and the two adjacent stride offsets,
clamping to the grid and filling repeated offsets from the nearest unused index
(ties lower). Include the incumbent. Select by total integer loss on development
tasks, break ties by retaining the incumbent then by lower grouping and smaller
index. On change, halve stride rounding down to at least one.
Generation one uses MNIST. Generation two uses both corpora, with equal task
counts. The resulting programs must be frozen before acquiring terminal data.

**Controls**. Compare the initial program, both selected programs, a static
nine-point grid (unchanged initial candidates), a nine-point archive using the
first winner then indices 4 and 9 and filling from 0 if needed, an ordinary
flat interpreter with the identical two-stage choices, and exhaustive search of
all 42 programs. Also compare raw confidence, global empirical by maximum,
per-view empirical by maximum, and per-view monotone isotonic calibration
(pool adjacent violations on observed vote counts, interpolate absent levels).
The latter use the same 512 local rows and no meta search. Count all candidate
and task evaluations, local fits and HIA calls. Repeated equal programs may
share physical computation, but report their logical cost separately. No
timing advantage is implied by equal candidate counts.

**Transfer**. Use [Kuzushiji-MNIST](https://github.com/rois-codh/kmnist), the
[CC BY 4.0 CSV conversion](https://huggingface.co/datasets/vincent-espitalier/K-MNIST-CSV/tree/95b3281e674ab9aedd932eae0003155f3f4969fc).
Only corpus metadata and HTTP availability were checked before this protocol.
Keep its first 800 training examples as references. Use the subsequent 20
consecutive calibration blocks of 512 and 20 consecutive blocks of 500 from the
test split. Freeze programs, then classify the test images and bind all
prediction digests before using test outcomes. Since each CSV includes its
labels, keep assignments and scoring in separate processes, with the scorer
reading the labels after prediction publication. Each image appears once per
base. No use of training ids beyond the first 11,040.

**Decision**. Primary estimates are earlier minus later Brier loss across the
20 paired blocks on each base for I0→I1, I1→I2, and I2 against each control.
Report the per-block vectors, means and three paired standard errors. Block
intervals are descriptive and conditional on shared exemplars. To support
sequential improvement, both changes must occur, both lower endpoints must
be positive on both bases, and the final program must beat non-equivalent
fixed-grid, archive, raw, empirical and isotonic controls on both bases.
Report ties and exhaustive and flat controls even if they preclude superiority.
The trial cannot certify open-ended RSI, lower system cost or universal
dominance. Do not replace a failed final program after opening the test split.
