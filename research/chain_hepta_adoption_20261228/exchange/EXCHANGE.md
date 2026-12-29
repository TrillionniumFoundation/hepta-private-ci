# Two-machine controlled research test

Use the existing merge306.py from sufficient_statistics next to participant.py.
Only the participant side reads the prepared public data. Run participant.py
with the window archive, first and one participant number, in turn for 2, 3, 4.
Move the three r files to a fresh coordinator. Run header.py there and return
header.bin once to the shared participant host. Repeat participant.py with
second and the same three numbers. Move the p files to the coordinator.
Check every received body against its prior digest before consuming it.

Run solve.py as described in SOLVE.md. Return the resulting model.bin
and invoke score.py with that model, the absolute reader path and the
prepared signal archive. This last step also uses the cold_handoff sibling.
Keep the prior held subject pair and feature contract. Record differences
from the prior three-person refit separately for packed bytes, scores,
decisions and correct counts. The three data owners are logical partitions
on one host. The second host only receives summaries. The transfer service
relays files. It is not a peer discovery mechanism. The statistics are
derived from public samples and give no formal privacy guarantee.

Data attribution to Barshan and Altun, [UCI Daily and Sports Activities](https://doi.org/10.24432/C5C59F),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Fixed window
selection, stated normalization and Fourier features apply.
