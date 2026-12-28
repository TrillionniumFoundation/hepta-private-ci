# Count ties are not uniquely learned edges

All 60 observed target bits have multiple maximizers of adjacent co-occurrence.
Every maximizing map has the identical sum of local count objectives. Test
action sensitivity using the original lower-index choice, upper index,
eight reproducible target-wise priority orders (SHA-256 on
["edge-diagnostic-v1", seed, target, source], seeds 0 through 7, lowest
digest) and one control conditioned on less frequent sources: among maximizing
sources use the lowest nonzero preceding frequency then lowest index.
These are single fixed choices, not selected from target results. Do not
promote the best one. For each, compare the exact total co-occurrence score,
outdegree concentration, balanced recall, accuracy range, disagreement
with the original and pairwise spread. Retain one edge per eligible target,
no inhibition of the same coordinate, no activity threshold. Fit again on
all training rows with the same native HIA kernel. Require all maps with the
same objective to agree for that objective alone to determine the action.
Also contrast freezing the original action model. The narrow purpose is
identifiability and sensitivity, not ranking by hidden labels. No new data.
