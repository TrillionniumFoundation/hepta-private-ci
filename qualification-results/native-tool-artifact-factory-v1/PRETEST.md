# Closed Artifact factory: source-only phase

This phase reuses the existing formal `LearningArtifactOwnerService`, research
root enrollment, retained key custody, independently anchored floor, protected
clock and directory identity checks. It adds no second owner implementation and
exports no arbitrary signing request or caller-selected profile.

`ResearchReadoutArtifactOwnerV1` retains its software-specific methods and gets
the same shared core through a private wrapper. Existing Readout directory,
schema, field order, root-signature preimage, lease/trust identities, storage
binding and floor owner remain unchanged. A real-owner test compares the complete
new encoded enrollment to the original strict Readout encoding.

`ResearchToolStateArtifactOwnerV1` is a distinct wrapper without dereference to
the software publisher. It requires an `AuthoredToolStateRootV1` and the explicit
conditional-state objective before creating any directory. Its directory,
registry, withdrawal domain, role identifiers, signed wire, signature domain and
floor owner are separate fixed constants. Its strict wire contains
`tool_state_root`, never `readout_root`. A normalized internal field retains old
software call sites; it is never the serialized Tool wire.

The new actual-owner fixture checks create-only enrollment, separate roles,
strict profile decoding, exact cold reopen and failure when the independent
floor is absent. It uses an authored empty root with existing fixture identity;
it starts no Python worker, publishes no learned model and executes no tool.
The existing fixture was already in Bazel compile_data.

All Rust tests and `just fmt` remain PRETEST and are owned by the root
coordinator's next isolated gate. No remote frozen source has been changed.
Tool publication, full predecessor payload/proof joins, later current use and
the explicit v3 planner are subsequent phases; this enrollment does not claim
those are implemented or tested.
