# Recheck the R17 article-level effect

The fixed evaluation directory cited by the NDU specification is
research/pft_fbsde_hepta/r17_risk_boundary_20261228/holdout/evaluation_v1
at hepta-papers 7bba3bf1e4920badbbc580ae915db31d2354386f.
Supply that local folder to paired.py. The script checks the three source
Git blob identities. It uses the two saved binary64 position losses per article
to form an exact rational increase in negative log likelihood. No fitting or
inference takes place. Keep generated measurements private.

Run python3 -ISBO paired.py "$ARCHIVE" from this directory.
The reducer recovers the 64 stored fractions, all three reported means and
all three original gate outcomes. It then applies controlled block and striped
partitions to the same 64 indices. Each layout runs five message sizes.
The partitions are alternate aggregation experiments, not original hosts
or additional holdout articles. An integer unit of 2^-50 exactly represents
the archived article changes. Each owner is assumed to have complete articles
from the same snapshot.

The engineering checks pass while average and upper-quarter label loss fail.
The original mean delta is about 0.01101750 and global upper-quarter mean
0.07173769. Selecting a quarter independently at 16 owners with contiguous
blocks would report only 0.05615541. For four contiguous blocks with pages
of four rows, the global reducer reads 24 rows over three logical rounds
and 600 application bytes. Asking for all rows uses 1351 bytes and one
round. This is an in-process message count under the stated encoding.
It cannot establish external service latency, adoption or generalization.
