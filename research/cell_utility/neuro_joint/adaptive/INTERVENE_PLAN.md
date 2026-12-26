# Is the learned circuit just a shared clock?

Inspection after the main run showed 56 of the 60 edges originate at bit
8 (at least one earlier assistant action). This is an exposed panel. Test the
mechanism by removing those 56 edges, keeping only them, and replacing every
eligible incoming source with bit 8 (except target 8). Contrast with an edge
map learned only from the previous-bit frequency, ignoring its target. Also
test the next most common candidate by replacing source 8 with bit 18 as a
shared signal, excluding self. Report the frequency and ties of the training
edges, not just maximum indegree. Keep the other settings of the learned-only
variant unchanged. Refit the readout from each changed representation, never
using held input to choose a branch. Include one post-fit ablation holding
the original action model fixed, to distinguish downstream adaptation.
Report raw, support-level and decision-level equality and paired changes.
Use measured identity, not correlation, to claim equivalence. A shared clock
does not require learning a large graph.
