# Source preservation for unchanged workflow behavior

This package records 93 three-way workflow resolutions whose complete incoming
YAML has the same typed structure and values as the merge-base YAML. Ordered
steps, run bodies, permissions, triggers, matrix values and action inputs are
unchanged. The Current parent has no active file at these paths, so its activation
state is preserved. One further file is absent in both parents and remains absent.

Each original is preserved byte for byte, with its original Git mode, under the
shared retained-16d1 originals directory. The custody index identifies the exact
Source or merge-base blob. No historical command is rewritten or executed.
The scoped .gitattributes entries preserve the original bytes at these paths.

The independent check rejected duplicate mapping keys and recursive YAML aliases,
retained scalar tags, and compared all nested mappings and sequences. It also
bound the current stage-0 and stage-2 workflow files and found no literal filename
references to this set. The repository history supplies context for preserving
inactive historical workflows; this decision does not infer a retirement policy
for workflows with incoming behavior changes.

This source-custody check does not establish runtime or whole-repository CI
qualification. Other unresolved workflows and their actual dependencies remain
subject to their own merge decisions. Protected HIA refs are outside this change.
