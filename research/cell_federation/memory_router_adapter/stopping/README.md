# Circuit stopping from actual committed updates

[DERIVATION_V2.md](DERIVATION_V2.md) is the reviewed current derivation.
The original version and both independent reviews are retained.

For the admitted fixed four-Cell map, the residual bound uses each Cell's
latest actual committed result and the exact value/feature inputs that produced
it. Those materialized input records outlive ordinary short-history pruning.
Missing records make the diagnostic unavailable; a newer state is no substitute.

The simple Q=2^24 integer gate is 16 L <= 5 Q, where
L=max_i(24 D_value,i + 3 D_feature,i + 40).
Under the stated contraction and arithmetic assumptions it implies error <=1/16.
A tighter support-spread variant uses checked i128 arithmetic. Its five-coordinate
shortcut applies only to the baseline own-ready specialization.

The diagnostic can stop a valid complete query before the conservative envelope
does. It combines by OR with the existing 78-transition serial or 52-transition
batch sufficient fallback. Replacing that fallback by an unbounded residual-only
wait would lose the established finite completion argument.

This is a conditional same-map numerical error bound. Current input/model
authority, complete real execution, worker quiescence and global risk/source
continuity remain owner obligations. A passing bound neither authorizes a new
query nor proves user utility. Older-map reuse requires the explicit functional
drift term derived in the note; parameter distance alone is insufficient.

The derivation and its reviews run no new model, Cell or native kernel.
Implementation and measured qualification are separate artifacts.
