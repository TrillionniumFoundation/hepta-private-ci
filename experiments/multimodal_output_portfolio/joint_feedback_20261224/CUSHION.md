# Can every output improve by a common positive margin?

The [development switch policies](SWITCHING_ZH.md) sometimes use margins
smaller than 1e-10. They protect average heads and individual utilities,
but not the interplay of head and speaker. Use the same development inputs,
nine risk-trained networks, three causal gates, external expiry, payments
and disabled reference. No new seed selection. Test these fixed rules
before opening the nine-speaker scores.

For a change in one of the five dimensionless losses (bounded transform,
text, image, energy, motion), first mix the equal-person law with a fraction
rho of an arbitrary person law on the calibration set. Keep probabilities
uniform within each person in this step. Then allow 1/512 mass anywhere
on the original recordings. Keep the existing component scales.

1. Minimize the maximum of the five worst changes over the common causal
   mixture, with rho set to 0, 1/4 and 1. This compares capacities to bear
   changes in group balance. The robust value must be nondecreasing in
   rho. Use all heads evaluated at the same controls. Check both tangent
   feasibility at the origin and the global continuous gap. Keep the
   deployed mixture only if Q24 orders strictly improve all five criteria
   and the nominal bounded loss does not increase on any speaker. The latter
   is a separate required constraint, included in the optimization.
2. For rho = 1/4, retain at least half of this achieved common improvement in
   all five criteria. Minimize the first robust criterion again. Prefer the
   first accepted margin policy to an unverified adjustment. If no strictly
   improving first policy is accepted, retain disabled. Price the actual
   integer lots for both stages, without slacks on any acceptance condition.
   Accept a strict improvement only if it exceeds 1e-12. Report discrepancies
   between ideal and rounded controls. Bounds from the continuous relaxation
   here apply to real mixtures before settlement.
3. Keep this one second-stage policy for a later comparison in addition
   to the original protected and disabled policies. Never tune rho against
   test. The observations concern empirical mixtures within a fixed support.
   Extrapolation to other speakers is a new test.
