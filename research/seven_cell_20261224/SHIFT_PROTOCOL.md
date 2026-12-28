# Follow-up after the negative two-generation result

This follow-up was designed after opening the first program results. Freeze
before using independent seeds 882001 through 882032. It cannot replace
the first result. The goal is to separate objective mismatch from proposal
search and from the information made available to a rule.

Use the same data generator, loss, estimators, stride schedule, archive,
fixed menu and coefficient fit as IMPROVER_PROTOCOL. Use the zero parent.
Each development generation now has exactly 48 cases from each of the four
families. The learner sees the observations and targets but not family tags.
Test separately on 256 fresh tasks per family, equal-weighted within seed.
Use both generation two and the original frozen program. Include ordinary
continuous calibration and report a fixed condition-aware estimator
requiring no development outputs. It drops the single +/-L outlier if present,
otherwise compares signs of four-reading sums in the two halves. Disagreement
or a zero sum returns zero, agreement uses all readings. Dropping an outlier
uses the remaining seven readings without a sign gate. Use HIA retention
2, radius 2L, zero uncertainty for that estimator. The primary contrast is
generation-two error minus this fixed estimator's error. Report paired
means and two-sided t intervals with 31 degrees of freedom. Report all
four family differences. A positive lower endpoint supports the fixed
rule only for this specified distribution.

Compute a separate exact integer Bayes reference under the supplied equal
regime prior and known uniform noise. Determine feasible intervals for the
latent location by intersecting the translated support bounds. Invert sign
on the first or last four readings for the two change hypotheses. Their
posterior numerators cancel. An extreme uniquely flags the corruption model,
so omit that reading. Use the conditional mean rounded to the nearest
integer, half ties toward zero. Verify the native formula against independent
integer minimization on small synthetic scales and a rational check at full
scale. This reference is privileged. Do not fold its gains into the tested
method, or use these data to tune the condition-aware rule. No production
adoption follows from this experiment.
