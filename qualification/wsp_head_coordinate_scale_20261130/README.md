# Fixed head coordinate-scale control

The original fixed-lr head-only control is already qualified separately. This is a preregistered, stronger baseline derived from the starting head geometry, before actual candidate quality evaluation.

For a fixed positive global c and W=cV, the ideal-real gradient satisfies gV=c gW. Joint gradient clipping therefore uses threshold 1/c in W coordinates. Adam moments satisfy mV=c mW and vV=c² vW. Using lr=.002c, epsilon=1e-8/c and weight_decay=.01/c produces the original V-coordinate AdamW update, including the same multiplicative decay.

The three original heads retain their exact starting F32 words. One c is fixed from all 3072 original head words; it is not selected from DEV or held scores. Original cached/objective, paired identities, minibatches, seeds, snapshots, protection and restoration stay unchanged. F32 arithmetic and independent reference matmul schedules need not be bit equivalent; the controls check a declared numerical tolerance.

The three new controls cover independent direct V-coordinate gradients at two scales, an actual manufactured128-update complete trial, and zero-scale refusal. They do not repeat the six already-qualified original controls and do not load private checkpoints or data. The actual matched study retains both original-recipe and coordinate-scale outcomes.
