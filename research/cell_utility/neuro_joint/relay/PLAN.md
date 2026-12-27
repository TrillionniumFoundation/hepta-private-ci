# Can a learned sparse circuit survive a complete weight reset?

Use only the previously exposed [SGD train and test files](../../transfer_domain/dialogue/README.md),
127 train files and 34 test files. Do not open dev. Treat dialogs as
independent evaluation units with possible template dependence. These
are virtual partitions of features within each dialog, with no personal
identity, actual peer deployment or user isolation. The test panel has
already been scored by previous experiments.

## Frozen data split

Reuse the same parser, step labels (any service request) and 320 causal
features except the intercept. No automatic replies. Separate train
dialogs A and B using the low bit of their full visible user token history
digest, only for offline partition assignment. Keep identical histories
together. Neither future tokens nor file, service or dialog identifiers
enter the model. Use the same split rule to diagnose stability across
two halves of test. Check train-test history disjointness. Fit and freeze
training digests before loading test. Do not carry any learned weights,
normalizers or optimizer state across A and B.

## Architecture and resource accounting

Take every eighth column, giving eight endpoints with eight structure
bits and 32 lexical buckets each. Each has a tanh encoder 40 to 4, its
own two 4-by-4 recurrent matrices and four biases shared across steps,
and four scalar readout coefficients. A shared scalar skip initializes
to one. Sum the readouts with one global intercept. For endpoint i,

    h0(i) = tanh(x(i) W(i) + b(i))
    ht(i) = tanh(h[t-1](i) U(i) + message V(i) + c(i) + skip h0(i))

For a directed Hamiltonian cycle the incoming message is the previous
state of i's predecessor. Two steps deliver 16 messages of four float32
values per example. One parallel round sends h0 from predecessor and
predecessor's predecessor directly, with identical reachable inputs,
local updates and bytes. Distinguish per-input delivery from offline
central training, search cost, final logit reduction, ingress, topology
and any unpriced networking. Compare an unconstrained single MLP
320 to 5 to 4 to 1 with tanh and biases. All four graph and single
arms have 1,634 fitted scalar slots. Also report a linear ridge reference
with fewer parameters. A central model needs no peer traffic.

## Joint optimization and transfer

For seeds 2412810, 2412811, 2412812 initialize a shuffled directed cycle
and train weight and order together on A. Optimize mean binary cross
entropy by Adam, batch 512, step .003, ten epochs, shuffle each epoch,
no validation, no early selection. Every eighth batch in epochs 2
through 8 propose a random transposition of two positions in the current
cycle, re-evaluate the current and proposed models with identical weights
on this training batch and keep the lower training loss, retaining the
incumbent on ties. Backpropagate through the retained two-step graph.
Freeze the final cycle, charging the search separately.

On B train independently from scratch with no graph search. For each
seed use the same initial graph weights and batch orders for these arms:

* The transferred cycle, two steps (primary).
* Fixed numeric cycle and a seeded randomly relabeled learned cycle
  with all directed edges changed, each retrained for two steps.
* Transferred order in one parallel round.
* Single dense MLP, same sample order and epochs. Ridge with penalty 4
  is a direct-solve reference on B.

On test additionally rewire the trained primary without refitting,
and zero each sender's outbound messages on both steps one at a time.
Compare actual degree and receptive sets and serialized payload sizes.
Validate gradients against differences on small synthetic inputs. Count
trained parameters, examples, graph trials, forward / backward message
payloads, central assumptions, and repeated use of the same input rows.
The architecture imposes a ring, only the order can be learned.

## Criteria

Score mean per-dialog Brier as primary, dialog accuracy, and step-balanced
accuracy. Average seeds before paired dialog resampling, report per-seed
dispersion and 4,000 paired 95% bootstrap intervals (seed 2412813).
Require at least .001 lower mean Brier versus each matched trained arm,
at least .001 worsening on inference rewiring, and no deterioration over
.001 versus the retrained random cycle on either half of test. Require
reproducible differential sender effects: in at least two of three seeds
the two test halves must each show a sender-ablation Brier range at
least .0005 and share at least one of the two most damaging senders.
Report cycle overlap across seeds, all individual failures, timing and
limits of attributing effects to specialization. This is an empirical
screen using known dialogs, with no independent users, execution rewards,
network security or large-model scaling claim.

## Secondary component test

Separately start from the same initial ring and admit any permutation of
predecessors without self-edges. Swap two destinations' incoming senders
uniformly among valid swaps on the same proposal schedule, with the same
weight and acceptance rules. This allows multiple directed cycles, but
still hardcodes unit in/out degree. Refit that frozen permutation from
scratch on B, plus a component-size-preserving random relabeling with
all edges changed. Report component histories, final size partitions,
cross-seed agreement and test differences. Enumerate all eight-slot
derangements for a uniform reference and repeat the same random proposals
with unconditional acceptance to expose proposal bias. Multiple components
alone do not show useful specialization. Flag an exploratory positive
only with multiple components in at least two seeds, .001 Brier gain
versus same-size relabeling and no regression against the transferred ring.
