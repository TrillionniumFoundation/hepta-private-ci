# Dual-reference follow-up

The first margin pass solved all 64 fitted rows but two audio drafts still
failed the independent decoder. Keep both previous experiments. Freeze the
positive checkpoint's inputs, posteriors, code choices and output layers.
Fit a second set of centers by the train-only spectral completion in v12.
Require the same margin simultaneously under both center sets, preserving
the 2+2+2 format. Compile without the evaluation dictionary. For the same
new inputs (47492414, 47492415), first price against the fitted neural
targets, then the second training-only targets, retaining both. Report
post-hoc results and include the single-reference alternative.
