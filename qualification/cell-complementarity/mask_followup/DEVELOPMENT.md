# Development evidence retained before followup freeze

Exactly one development pilot ran on already-seen seed901001 and phases90/91.
All four classes used256 length8 training episodes and512 evaluation rows at each
length. All three profiles and two flat controls used256 updates; no learning
budget, seed, model capacity, event encoding, or acceptance threshold was tuned
after these results. The pre-result source snapshot contains the derivation,
three-arm design and statistical/qualification criteria. The final tests additionally
check identical parent parameters across profiles; model/training code is unchanged.

| Task | Length | Raw accuracy | Masked accuracy | Event accuracy |
| --- | ---: | ---: | ---: | ---: |
| constant_mode | 8 | 1.000000 | 1.000000 | 1.000000 |
| constant_mode | 16 | 1.000000 | 1.000000 | 1.000000 |
| observed_switch | 8 | .537109 | .988281 | 1.000000 |
| observed_switch | 16 | .509766 | .298828 | 1.000000 |
| hidden_goal | 8 | .492188 | .490234 | .490234 |
| hidden_goal | 16 | .494141 | .470703 | .470703 |
| hidden_mode | 8 | .490234 | .503906 | .503906 |
| hidden_mode | 16 | .517578 | .492188 | .492188 |

Masking improves switching at the trained horizon but makes this longer-horizon
development result worse. That failure is retained, not repaired by selecting a
different seed. For constant_mode length16, masked accuracy remains1.0 yet factual
NLL worsens from .000791 at length8 to .083500; event NLL is .000817 at length16.
This illustrates why action accuracy alone can hide deteriorating predictions.

For hidden_mode, raw NLL is1.637712/1.912660 and Brier .378492/.404598.
Masked NLL is .693778/.695574 and Brier .250315/.251211; event NLL is
.693778/.695568 and Brier .250315/.251209. Near-chance accuracy therefore coexists
with very different calibration. No representation recovers the missing mode.

Both flat controls match their corresponding Cell models exactly in parameters
and predictions. Missing-action nuisance changes and event idle extensions have
zero effect under their designated invariances. Raw switching actions change on
246/512 rows at length8 and296/512 at length16 when nuisance actions are negated.
All original rows, predictions, artifacts, source snapshots and receipts are kept.

The pilot consumed27.908216641 wall seconds and23.291036799 process CPU seconds,
including all model/control fitting, evaluation and its recorded data/artifact I/O.
It ran locally with NumPy2.3.5, Python3.12.16 and one BLAS thread. These are measured
bounded-development costs, not cloud time, energy, or a20-hour work claim. Eight
focused tests passed; their raw logs and source-bound receipt are also retained.
