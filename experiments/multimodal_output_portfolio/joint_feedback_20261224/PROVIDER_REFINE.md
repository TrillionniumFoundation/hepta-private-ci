# Reducing the seven remaining gaps in the supplier lower objective

The published first pass used at most 72 cuts iterations per problem. Five
joint directions passed its stopping rule and seven did not. Keep that study
and all its transferred data unchanged. This follow-up is a numerical
optimization exercise on the frozen training support only. It does not
override a single transfer decision. Keep the original post-settlement
and conservative objectives separate.

Start with each earlier integer witness for the conservative objective.
Solve a sequence of trust-region linear upper models around the best
settled witness. Scale each provider coordinate by its maximum nominal
lot over the box. Repeatedly reconstruct the actual exposure after
truncation. Add the violated or nearly binding supports, including changes
of the worst head and changes of all recursive slopes. Include occasional
unrestricted masters. Only a full-domain bound can tighten the reported
upper limit. Accept incumbent changes using exact integer execution and the
original fixed envelope. Keep the previous upper limit unless improved.
Run up to 240 new iterations per open instance and report all remaining
gaps at the original tolerance of max(2e-9, 0.01 upper). This target
concerns the conservative surrogate, not the posterior objective.
No new test on held-out people, fee selection or change to the service.
