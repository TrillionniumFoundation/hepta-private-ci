# When outside the source support, also check support of the helper

The same 16 panels have now all been scored. Do not infer external accuracy.
Keep the original models and code (including weight, feature and task ordering)
and the 11-shifted-panel split. Diagnose before repairing. Report exact
frequencies of input violations of every source null-space relation. The
feature for having seen a visible user event is coordinate 23, counting
from zero. Do not use hidden user calls. Test whether the user's absence
is sufficient to force the branch. Prove it or give a counterexample.

Without any new training, compute both exact row spaces from the original
training design and the 3,831 adaptation rows. Only choose the destination
if in its span and outside the original span. Check the simpler rule
requiring a visible user event for the specialist and the exact destination
lookup version. Report how many rows are unknown to both and how a fallback
to source performs. Do not claim a fallback improves an unchanged prediction.

Then allow a new expert without a workflow or teacher identifier. Use all
successful GPT and o4 examples from the first 76 grouped tasks of each
workflow variant (default, op, no-user, no-user-op), assistant-visible only.
Separate zero-user and at-least-one-user rows before fitting, by feature 23
only. No trial, source, paired-user event, testing target or reward in the
model input. For each cohort add ridge 4 around the original model, and the
same 1/16 output anchor term as the original edit. Also measure a no-anchor
fit there. No metadata about the domain is available at routing time.
Reject specialist switching for rows in the old span. Primary new route:
when in the destination cohort's support and outside old support, use the
new anchored specialist. Otherwise source. Compare additionally a hybrid
that uses the old telecom specialist on in-support visible-user requests
and only the new no-user specialist elsewhere, with the exact two-sided
support check. Include a constant always-tool and a setup with only the
new cohort experts as controls. Report the number of training steps, labels
and zero-success tasks. If success conditioning yields zero training rows
for a cohort use only the source until more data are authorized. Still
report the control using all training decisions (success or failure).
Compare all arms on all panels, retaining the old 2+3 criteria, exact same
11-panel criteria and adjustment. No claiming equivalence to ordinary
users or collecting user data. No external execution.
