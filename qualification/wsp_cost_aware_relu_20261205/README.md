# Exact cost-aware piecewise-linear construction

This directory now contains generic mathematical source and an anonymized
summary. Raw observations, graph and curve parameters, generated network
weights, execution plans, transport receipts, and operator metadata are held in
a private evidence capsule. `PRIVATE_EVIDENCE_REFERENCE.json` identifies that
capsule by size and SHA-256 without exposing an access link.

## Publication correction

The repository is public. The initial publication incorrectly relied on the
repository name as an indication of privacy. This ordinary descendant commit
narrows the current tree; it does **not** remove the earlier commit or its
contents from Git history. Historical access and removal require action by the
repository owner. See `PUBLICATION_CORRECTION.md` for the precise distinction.

## Mathematical result

For a finite acyclic decision graph, nonnegative additional cost, bounded
terminal reward, and probability intervals intersected with a simplex, exact
piecewise-linear lower and upper Bellman envelopes can be constructed by
refining all relevant curve intersections. Each resulting curve has a finite
ReLU representation. The generic proof and assumptions are in `THEOREM.md`.

`cpwl.py` is the original generic exact-rational algebra module, preserved
byte-for-byte. It provides bounded curve operations, interval-simplex
expectations, action maxima, policy partitions with explicit ties, and hinge
compilation. `controls.py` contains synthetic deterministic arithmetic controls;
those controls do not replace qualification on an actual graph. The publication
correction reruns neither controls nor science.

The preserved experiment constructed a network with 194 ReLU units over a
62-state successor closure. A separate verifier checked 49,157 conditions,
including interval-wide identities, probability-simplex vertices, policy ties,
and correspondence to retained finite-cost results. The summary contains only
aggregate counts and scope flags. The exact input observations and generated
parameters are intentionally absent from this public directory.

## Scope

This is an exact-rational construction for an enriched representation that
includes explicit state identity and additional cost. It is not an edit of the
existing affine neural readout, a proof that the existing representation has
adequate capacity, a floating-point executor qualification, a transaction-owner
qualification, or a generalization result. The lower-envelope policy is tied to
the declared interval model; it is not asserted to solve arbitrary globally
coupled uncertainty. No live model or deployment was changed.

The generic output format permits signed hinge weights. The retained experiment
used zero negative output weights. That observation does not establish that
negative weights are unnecessary for all inputs.

## Verification of this public package

Run `python3 verify_public_scope.py` to verify the exact ten-file inventory and
the nine manifest-listed file hashes. This is a publication-content check. It
does not recover the private evidence, recompute the research experiment, or
authenticate the original environment. The private capsule preserves the
original files and complete failure/provenance records without changing them.
