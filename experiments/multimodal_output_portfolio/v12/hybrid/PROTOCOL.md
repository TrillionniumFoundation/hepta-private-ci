# Structured initialization, then joint learning

The random-start joint run had 202, 344 and 82 four-way correct answers
on the 1,024 held-out-code cohort. Retain the exact 8,028 trainable
parameters, seeds and initial draws of the controller. Replace the
400-step warm start by the training-only complex least squares factors.
Normalize their products for the orthonormal FFT. Keep the joint
160 updates and learning rates. Test the existing profile evidence as
well as scale-mixture evidence learned from training residuals, with
lookup interpolation. Compare warm, non-recurrent scoring to both
first-passage and ordinary gate retraining. Costs include the lookup
tables separately. Never expose test labels to inference.

Retain the original held-out draws, plus two new 4,096-sample groups with
seeds 172834810 and 172834811. Equal-seed model arms use identical data.
Primary measures are all four emitted streams decoding to the true code,
codebook round-trip and CE of the original utility at eta 2. Keep all runs.
