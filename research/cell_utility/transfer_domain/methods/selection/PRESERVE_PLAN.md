# Preserve an unseen-method winner before using names

The mean of two readouts with name transfer improved overall selection but
ranked only 35/214 previously unseen names correctly. The pure transition
cosine ranked 95 and the original reference 64. All data are exposed.
Do not relabel the failed primary comparison as a success.

Fix the transition head and cosine C as a fallback. On each prefix partition
the entire target catalogue into pairs whose method names exist somewhere in
training and all remaining pairs. Preserve C's decision, including rejection,
whenever C is tied or selects an unseen name. Otherwise rank known pairs alone
using (C+M)/2. If that ranking is tied, preserve C. This rule cannot lose any
correct C prediction of an unseen method or introduce a new proposal for
an unseen name. It can still harm individual known methods. Do not use the
true label for selection.

Use the same 30 pairs, interaction gate, old 24,363 prefixes and locked
53-column transition readout. Also measure two alternatives to resolve
identical method names at different services. When the predicted method name
is offered by the most recent historical service, prefer that provider, or
refuse in every case with more than one provider. No filtering by current
service annotation. Report provider-only gains and harms, first and later
calls, improvements and regressions against C by method and catalogue group,
paired dialogue accuracy against transition C and original C (10,000 draws,
seed 24122686 and Bonferroni quantiles), and timing errors unchanged.

New diagnostic criterion for the conservative rule without provider override:
retain every correct unseen C selection and the set of all unseen C proposals,
gain at least 100 net correct gated actions against transition C without
altering reply/call predictions, both adjusted lower bounds positive.
Provider policies are separate diagnostics. Only use earlier service names
to reduce uncertainty. No invocation, disbursement or deployment.
