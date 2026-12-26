# Joint control training plan

Keep the exported seed-11 neural codebook and progressive six-bit pack fixed.
Optimize the recurrent evidence weights and a new output controller for the
terminal utility actually delivered after the interruptions. Train on the
original 4096 examples of 60 codes. Integrate all 64 possible initial
decisions, every feedback action and both service regimes exactly. Decoder
content for code c is fixed before the first refinement. The actor observes
its own proposed code and its progress, never the target or regime.

Use the posterior at temperature one in training, and test both randomized
emission and deterministic mode selection. Actor input per head includes
progress and the success probability given the observed service history,
plus all three reconstruction losses against its own trained spectral anchor.
Use a shared small neural policy, three initializations 11, 23, 37, 100 Adam
updates of full-batch risk plus .01 supervised cross-entropy. Ablate the
subsequent update of the recurrent evidence weights and compare the untrained
actor, a uniform one-per-head allocation and exact four-slot planning.
New draws use seeds 47492530 and 47492531, 2048 each. Keep all outcomes.
This is a direct training check in the calibrated service model. The service
law, finite code structure and anchor table are supplied as structural priors.
