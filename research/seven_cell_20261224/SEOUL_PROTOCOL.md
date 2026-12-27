# Choosing where to split when 48 states are available

Prospective transfer from the UCI 275 post-score allocation analysis to
[UCI Seoul Bike Sharing Demand, 560](https://doi.org/10.24432/C5F62R).
Checked repository metadata only. No data file has been obtained yet.
All comparisons use the 8,760 records in chronological order. Check and
report all gaps, inactive service records and unusual input encodings.
The population includes holidays and inactive service. For each source
index i = 0,...,8758 the binary outcome is whether **the next recorded**
hour has at least 700 rentals. Use only the hour, working day and observed
temperature from row i. Working day means Monday-Friday and not a holiday.
Split temperature at 15 degrees C (greater or equal goes right). Do not use
current demand, next-record conditions or service information as features.

Indices 0 through 2879 initialize the models. At each of 2880 through 4319,
predict before receiving the corresponding result, accumulate squared error
for each encountered node, then update. All choices and deployed counts are
frozen after 4,320 examples. All 4,439 future predictions and states must be
frozen on GitHub before using any corresponding label. Keep future features
and outcomes separate. Report everything even if the primary comparison fails.

## One allocation decision per hour

Use the same KT counts and the same five legal subtrees of each observed hour
as in NICHE_PROTOCOL. For each structure sum the Q40 squared losses incurred by
its terminal nodes on the 1,440 prequential calibration examples. Select the
forest minimizing this past sum under **exactly 48** terminal count words.
Use a dynamic program with a checked HIA numeric transition, and recompute
independently in host integers. Ties use lexicographically smaller choice vectors
in hour order, with choices 0 = stop, 1 = day, 2 = split only the working child,
3 = split only the other child, 4 = split both. No post-selection refitting
or editing. Keep inactive leaves, charge their storage. Count the extra history
used to select the structure separately from the size of the deployed model.

Primary: strictly lower fixed future Brier than both (1) 48 day leaves and
(2) the 48-leaf maximum posterior structure using all 4,320 examples. MAP uses
the subtree masses in NICHE_PROTOCOL and the same tie rule. Score hour only,
full 96, soft posterior prediction, latest 1,440 frequency with Laplace
smoothing and 1/2 separately. Include calibration, first vs second contiguous
half, and a post-score optimum of the same frozen tree family at all attainable
budgets. Report if the selected structure would meet a stricter standard of
beating every comparator. A tie never suffices.

## Cold use and second endpoint

Deploy only the 48 selected count words and the routing plan, with a fresh
process rereading those data without a dense training tree. Require exact
agreement on all 4,439 fixed Q20 predictions. After the freeze, separately
score sequential prediction with immediate feedback, keeping all structures
fixed. For the selected 48-leaf plan, checkpoint after 2,219 future records
and pass the second part to a fresh process. Require exact agreement with
a complete one-process run, check the final counts, and keep the static scores
separate. No repeated search using the held-out answers. This experiment
tests a state allocation rule under calendar shift, not a default product
owner or a proof of recursive improvement.
