# Public PTQ weight-only audit — DRAFT

This directory contains a source-only proposal bound to three exact public author
artifacts. No arrays, data, model, editor or optimizer have been run by this draft.

- source/ptq_audit.py: native RTN reconstruction, final stored P2 replay, separate
  deterministic conv / conv+FC endpoints, protected-word checks and rational
  per-group residual audit.
- source/author_subset.py: full-source-authenticated AST function extraction; no
  original module main/evaluator import.
- source/input_reader.py: exact three-file whole pins before NPZ/array parsing.
- source/run.py: bounded create-only full-artifact journal and refusal/prefix
  entry. It refuses DRAFT status and requires a separately reviewed owner.
- PROTOCOL.json: source and input identities, caps, unresolved execution gates.
- THEORY.md: mathematical claim and its reachable-feature limitation.
- REPLAY_PLANS.md: proposed five-arm full-CIFAR test and separate restricted
  AdaRound, neither authorized or implemented as a model runner here.
- author/: exact MIT author files needed by the weight audit.
- reference/: exact read-only source evidence used by the future plans; these
  are not imported by the weight audit.

No command is provided as an execution instruction until the owner, request and
provider are reviewed. A future frozen entry would use Python -B source/run.py
with --protocol/--protocol-sha256, --inputs and a fresh --output directory.
The current protocol's DRAFT status intentionally refuses that operation.
