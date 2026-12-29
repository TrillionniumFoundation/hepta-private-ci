# Publication pointer is authoritative

The V1 implementation's local `published` Boolean was set immediately after the
single Live assignment. A BaseException could arrive between those two bytecodes.
Treating a still-false Boolean as evidence of no publication could then restore
the old state. The source-level defect was independently found before new runs.

The failure handler now always retains the actual locked `self._live` pointer.
It compares that pointer with the operation's original Live to report actual
publication. The lagging local Boolean and disagreement are retained as audit
fields. Neither an updated state/map/C nor a staged metadata publication is
rolled back because the Boolean assignment was not reached. Poisoning is a new
metadata replacement over that actual retained state.

A prospective zero-model control must present the handler with a new Live and
a false local flag, as occurs at this precise interruption boundary, and verify
new state/map/prefix/pending/lineage survive. Testing only an exception after
the Boolean is true would not cover the defect. No control has executed in
this amendment; original source and all earlier evidence remain unchanged.
