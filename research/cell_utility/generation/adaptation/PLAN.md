# Does a reusable generator help an independent source join cheaply?

Compare direct local edits with gradient tuning of the same neural
base. Use only [SGD training counts](../neural/PLAN.md) for the
frozen starting point, seed 24122712. Recompute and verify the full
training profile before admitting a local update. No persistence or
network transmission of the network or training statistics. Fit the
two independent [public teacher domains](../teachers/PLAN.md) as before.
All evaluation sets have been used previously and are diagnostic.
No inference input from the evaluation teacher, user, task, reward,
or domain label apart from selection of the local expert. Five-byte
prefix of this answer only, exactly as in the [study](../neural/README.md).
Teacher-forced probabilities, including EOS. No right to use private
conversations inferred.

For each domain retain the two sufficient-statistic deltas independently.
Use both together, or either separately. Evaluate the raw base and apply
the R rule to the local array, reusing the fixed network. Confirm exact
counterfactual withdrawal for each source at both table and prediction
level. Retain the current G, fixed and trial-posterior teacher baselines.
Controls for both sources together: reinitialize all optimizer state,
tune all layers of the same base for 1,4,12 passes over local training
rows at .001 without decay using the same shuffled chunk scheme, seed
24122717 plus domain index. Include raw tuned network, the same R after
tuning, and a fresh 12-epoch network trained on local counts only with
the original schedule, seed 24122712. No reuse between domains. Verify
no base mutation. Record both optimizer and full cost. Compare
additional single-thread CPU after common local count extraction,
charge separately for forming counts and base training. Compare
the extra cost of rebuilding after GPT withdrawal. All timings include
only the operations stated, without inferring real-time service cost.
Test previous-distribution retention by computing mean exact SGD
training objective at the base and each tuned endpoint. This is a
retention proxy on the training distribution.

Primary comparator is the frozen R vs (i) local G, (ii) fixed teacher
mix and (iii) the paired R after four passes of gradient tuning for the
o4 panel in each domain. Also require no harm vs G on each other panel.
Use equal task means and paired whole-task percentile bootstrap, 10000
draws with seed 24122719 + three times domain index + source index.
Bonferroni family of ten. Require simultaneous positive lower endpoints
for (i) and (ii) and greater than −0.01 for (iii) and the other panels,
plus improvement over G on unseen whole replies in both o4 panels.
Report wins and regression magnitudes. Separately report the complete
quality/time frontier. Do not relabel a winning exploratory control as
the primary. No service, settlement or convergence claims.
