# Complete Tool transition bytes: source-only phase

`OriginalToolStateTransitionV1` validates a bounded complete historical proof,
the actual full prior checkpoint bytes and full output bytes. It reuses the
existing Tool result codec and synchronous transport-record validation. The
original process framing digest now has one implementation shared by capture
and history. No source lookup, process launch or authority mutation is present.

The joins include request/response/preparation/terminal hashes, original capture
postchecks, complete Dataset and public inputs, immutable prior pin, original
Observer/Evaluator payload commitments, original ModelUpdate lease and its exact
scope/request binding, typed dispatch witness and the acknowledged original time
window. Restore/no-change cannot be a new derived transition. The actual typed
material constructor now performs this full join before returning publication
material and still performs its original live Dataset checks afterwards.

The type is descriptive. It creates no opaque capture, Frozen Dataset, lease or
current right. It retains the complete original signatures but does not establish
their current trust from caller-supplied proof alone. Publication must still use
actual typed material and independent owners; cold use must load each real pinned
parent, the original committed proof and actual current ancestry/source rights.

The fixture is the complete 162,206-byte native proof from the original timed-out
lifecycle. Its SHA is
`2b2b36e8181f7918edf83749d22b4c09a27c80b3cf934cdb0d2b583a85fbdf9d`,
recovered from redundant complete records only after matching the pre-existing
original index. Tests retain the real original bytes and mutate only local data:
different full prior/output, truncated/wrong committed proof, broken nested
ModelUpdate/Dataset/process links and elevated authority claims. The new
compile-time fixture is included in Bazel compile_data.

Rust tests and formatting are PRETEST, owned by the root coordinator. This phase
executes zero children, tools, fits or new science. The original native update
remains an actual earlier success; no new test is retrospectively attributed to
that frozen source. Ordinary Tool publication and full cold ancestry composition
are the following stage, not outcomes claimed by this codec.

Independent review found and closed the Memory-body edge: each complete retained
Memory content is strictly parsed as public Tool exposure and rehashed, then its
deduplicated full-byte map must exactly equal public inputs/request sources.
Different Memory grants for one body keep all original metadata without creating
another exposure. The additional test covers changed/omitted content and lawful
duplicate grants. V2 complete-manifest ancestry text is retained here; actual
ancestor eligibility remains the separate complete lineage/current-owner gate.
