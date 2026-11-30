# Cross-lexicon acoustic encoder transfer by direct head fitting

Only the 1,038 selected English training utterances entered source feature statistics, English head initialization and source representation learning. German support candidates came from 1,074 distinct training-speaker utterances. The evaluation has 970 German utterances from the two people absent from all support and pretraining. Among the German candidates, 1, 4 or 16 labels per target class are used; target learning solves one ridge system and never changes the encoder. The German test candidates are limited to the known German vocabulary. No language router or 20-way retention is implied. We averaged two source initialization/minibatch seeds crossed with four nested support seeds on the same held recordings.

|Frozen target features|German 1-shot|German 4-shot|German 16-shot|
|---|---:|---:|---:|
|Raw 360 statistics|41.62%|48.58%|54.61%|
|Financial, initial 360 features|35.46%|43.94%|51.01%|
|Financial, English-trained 360 features|37.96%|47.65%|55.85%|
|Adaptive recurrent SNN, English-trained 68 features|32.13%|43.76%|62.78%|
|Causal attention, English-trained 16 features|35.86%|58.75%|74.42%|

The registered narrow financial-transfer criterion passed: with English feature units fixed, source training of the financial encoder added 3.71 and 4.85 percentage points at 4 and 16 shots, and the trained 16-shot financial feature head exceeded the raw statistical feature control by 1.24 points. Attention and the adaptive recurrent SNN both achieved higher 16-shot accuracy. Their stronger performance despite smaller feature dimensions cautions against interpreting a passed within-model transfer gate as best-in-class performance.

Scoring the downstream target instead on the ten English classifier logits puts every source in an equal-dimensional coordinate system. At 16 shots the resulting German accuracies were financial 73.07%, causal attention 72.46%, raw-stat English classifier 70.72% and adaptive recurrent SNN 68.72%. The 0.61-point financial/attention difference describes these fixed people, seeds and supports; it does not establish superiority. Neither encoding nor source classification consulted German test statistics. All target supports, per-speaker scores, class scores, target-fit times, alternative support-only standardization, held predictions and source weights are retained in the evidence ZIP.

English source training used BP. Target ridge fit needed no BP. Source parameter counts changed with the ten-way head: raw 3,610, financial 4,030, adaptive SNN 6,950 and attention 7,470. Cross-language vocabulary transfer within one cochlear modality is the scope of this test. The full frozen/acoustic comparisons and equal 20-way parameter counts are reported separately.
