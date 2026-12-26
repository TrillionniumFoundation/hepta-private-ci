# Can a direct teacher head train and serve across eight small cells?

Motivated by the [training-only selectors](../teacher_stack/PLAN.md),
which all chose the direct linear readout on structural plus lexical
features. Use its fixed six public panels and all four matched arms.
Keep the same task split and target observations. These targets were
already used in other comparisons. No new external queries or
deployment. Bind inputs and programs before fitting, then fit results
before scoring. No teacher-specific feature or extra training label.

## Different arrangements for feedback and inference

For training, split events into eight owners by sorted training task
position modulo eight. Whole tasks stay together. Aggregate unpenalized
Gram upper triangles and right hand sides in binary64, with penalty
4 once on all 321 coordinates including the intercept. Compare to
the centralized direct head and to averaging individual ridge heads
by row count. For the latter give each owner penalty 4 times its
fraction of all rows, so the sum of local objectives equals the
centralized objective. Reveal all owners' sizes and verify normal
equation residuals. Compare full rebuild after withdrawal of owner 3
with subtraction from the aggregate. This is a fixed feature map.
Report errors in coefficients, probabilities and threshold decisions.

Count upper-triangle and model bytes on the seven owner-to-root links,
including a row count and a 20-byte application header. Also serialize
a lossless nonzero upper-triangle representation with a bitmap and a
raw sparse-feature control with packed labels. Include dissemination
of a complete head to all seven owners when replicated, separate from
the alternate inference split. No claim that data or moments are safe
to disclose. Time computations and marshaling separately.

For inference, split 320 coordinates by index modulo eight, not by
training owner. One root holds the intercept. Encode both input and
coefficient as signed fixed point with 8, 12, 16 or 24 fractional bits.
Use a single local dot product over each shard's 40 values, seven remote
partial integers and exact integer addition at the root. Prove a
range check for respective 3, 4, 5 and 7 byte signed messages under
the feature contract and measured coefficient norm limit 21. Verify
every result against a monolithic integer dot product and audit
deviation from the central binary64 predictions. Use Q24 as primary.
Require exact fixed-point reconstruction, no overflow, report worst
absolute deviation and any strictly-greater-than-half decision changes.
Do not infer a guarantee for all future threshold decisions.

## Charge all links

Use the prior bit-exact sparse user codec for each endpoint and for
a centralized comparison. Serialize one task per batch, including
the root's input. Charge each frame its actual 20-byte application
header and each returned clipped probability eight bytes. Include
setup of each fixed-point model shard and acknowledgement separately.
Report single-task and amortized input, intercell, response and model
bytes. Use local serialization only, excluding transport protocols
below the application layer. Report accuracy per task, matched
teacher controls and total costs for every arm. Do not count the
three repeated SGD feature seeds as different direct models.
