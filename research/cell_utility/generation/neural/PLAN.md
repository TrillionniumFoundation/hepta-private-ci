# Neural next-symbol model and direct conditional edits

The previous generative studies used learned mixture gates over prebuilt
byte tables. Here train every layer of a small neural generator from
scratch and compare to both a direct table update and a hybrid that
modifies every conditional distribution with a neural prior. No claim
about speed of a particular large model. The same exposed public SGD
splits, raw assistant-byte targets, start padding, end token, no current
user input, no service information. No messages, weights, generated
samples or prefix IDs released. Score teacher-forced responses only.

## Fixed objective and resource envelope

Each method sees exactly the preceding five symbols with no access
to a prior response. The training loss of a prefix-conditioned network
depends only on the transition counts. Use the [combined count data](../COLLISIONS.md)
for all methods and verify total mass. Compute from scratch, no private
model or downloaded checkpoint. No selection by held-out score.
Use one fixed generator seed (24122712) and a small independently
initialized sensitivity pair (24122713/4). For each prefix learn a
shared 24-dimensional embedding per byte or start, concatenate five
positions, a 128-unit tanh layer, a 128-unit tanh layer with residual
connection and a 257-way softmax. All weights, biases and embedding
rows train by backpropagation. Shared start embedding, no fixed teacher
logits. Use CPU float32 for training, float64 numerical gradient
checks on a small parameterization. Softmax scoring in log space.

Optimize by Adam, 12 epochs, leading learning rate .004 for eight
epochs and .001 thereafter, batch size 1,024. Split positive transition
counts into chunks with multiplicity at most 16 and uniformly shuffle
chunks per epoch. Normalize each stochastic gradient by nominal batch
rows times the mean chunk mass. Preserve exact objective in expectation
at a fixed parameter value, including the shorter final batch under
a stated convention. Verify the exact weighted gradient vs explicit
duplication, and tied-row accumulation by central differences. Report
training objective at epochs 0,1,4,8,12. No test scores to choose the
model. Freeze training code before scoring. Account separately for
count extraction, compressed representation, parameter and optimizer
bytes, training passes, CPU times, end-to-end timings and scoring.

## Controls and test

Compare G, the [reproduced exact fixed half mixture](../mixer/README.md),
with the raw neural distribution N, a .5/.5 G and N mixture, a table
with one write at the five-byte context using prior N and weight 16,
and a hybrid H. For H, start both original paths at N instead of the
unigram. Apply the original interpolation weights at each suffix, then
average. Do not update N during editing. The prior can vary between two
queries sharing the same shorter suffix. Derive the effective contribution
of N at each query. Primary comparison: an alternative R uses the original
lower-order estimate (mean of the two distributions **before** adding the
five-byte counts) and N at 1/2 each as the prior of the final update.
Equivalently average G with the five-byte write on N. Include an explicit
algebra check. Explain why the direct and neural objectives differ.

Use all seeds and both panels. Test the per-dialogue loss reductions
of R compared with G and N on dev and test, using the mean per dialogue
over seeds and a Bonferroni family of four (10,000 dialogue resamples
with seeds 24122715/6, same sampled indices for all models). Require
all adjusted lower endpoints strictly positive. Also require R strictly
beats both controls on unseen replies in each panel for each seed.
Report losses for prefix previously seen or absent from the training
context dictionary and previously observed or absent next transitions,
not just means. Report sign variation over seeds. Neither speeding up
unrelated model classes nor equality of the uncontested ML optimum
constitutes a general replacement for deep training. No actions or
payments.
