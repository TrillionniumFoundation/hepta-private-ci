# Matched trained classifiers on genuine cochlear spike streams

Each model has exactly 7,640 trainable parameters and uses the same corrected chronological or shuffled SHD panels, 2,112 training utterances, two 192-update minibatch streams, learning rate and gradient clipping. All measurements below use the 1,840 completely unseen-voice utterances. Each initialization fits a class head to training labels on fixed initial features. Subject 4 and 5 scores correspond to chronological training and evaluation. The explicit attention and adaptive RSNN also ran a causal-prefix test. Every saved checkpoint reproduced its held decisions.

|Architecture|Speaker 4|Speaker 5|Pooled chronological|Pooled shuffled|Chronological fit seconds|
|---|---:|---:|---:|---:|---:|
|Financial price, claim, absorbed mass|67.94%|63.94%|65.90%|40.71%|4.69|
|Same absorbing transport with location moments|67.17%|62.87%|64.97%|40.16%|4.69|
|Three hard LIF thresholds per band|60.67%|57.98%|59.29%|36.52%|1.78|
|Hard LIF plus continuous membrane residue|62.89%|56.54%|59.65%|38.15%|2.43|
|68-unit adaptive recurrent SNN|57.33%|70.80%|64.21%|50.76%|3.28|
|2-layer causal attention, width 16, four heads|64.78%|73.30%|69.13%|53.78%|2.56|

The strongest simple baseline here was the frozen 360 raw-event statistics with a closed-form OAS head, 80.76%. Fixed financial features plus ridge gave 65.43%. Direct ridge on a randomly initialized adaptive recurrent core and attention core gave 49.18% and 41.17% averaged across their seeds; joint CE training changed these to 64.21% and 69.13%. Input mixer and head training substantially narrowed the difference from hard LIF. Greater recurrent connectivity and adaptation further narrowed it, with opposite rankings across the two unseen voices. The registered matched attention beat the financial cell by 3.23 points averaged on these recordings. These results address a small architecture, data selection and specific training budget; held-speaker population generalization remains bounded by the two official new voices. Times exclude feature/initial-head construction. Full component-level timings for the new heads are included in extended_summary.json, along with per-seed scores.

Shuffled train and shuffled test use the identical per-source-index random bin permutations as in the frozen protocol. Each bank is fitted in the same ordering in which it is scored. The hard SNN spike function emits exactly 0 or 1 with a separately specified surrogate on backward. Attention and RSNN both matched causal prefixes under future-input perturbation. All completed fits were performed on CPU single-thread workers. A Kaggle plan or queue is a different execution environment and does not enter these timings.
