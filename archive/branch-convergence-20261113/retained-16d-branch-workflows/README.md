# Explicit historical-branch workflow preservation

These 13 incoming workflows only trigger on the literal historical branch names
listed in custody.json. They do not provide a general main or pull-request gate,
a manual workflow_dispatch entry, or a reusable workflow_call entry. The Current
parent has no active file at their original paths. That activation state is kept
during the authorized ordinary-branch consolidation into main.

The complete incoming Git blobs and original modes are retained under originals,
including all changes relative to their merge bases. Nothing inside those
workflows is rewritten or executed. Scoped attributes prevent line-ending
conversion. The independent review binds all 385 current/incoming active workflow
index entries and finds no other literal filename reference to this exact set.

This decision applies to the listed branch-only workflows. General PR/main gates,
manual workflows and reusable workflows require their own merge decisions.
This package makes no runtime qualification claim and changes no protected HIA ref.
