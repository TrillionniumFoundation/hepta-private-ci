# How to repeat the operator crossover

Use the environment in [REPRODUCE_MORE](REPRODUCE_MORE.md) with GNU gzip for the historical Unix compress member. Run from this folder with HEPTA pointing to the [pinned compiler](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923). Set T to a fresh directory, D to a folder of development archives and E to a separate folder with the target archives. Do not distribute datasets with these results. The public source pages are linked from the [plan](DISCOVERY_PLAN_ZH.md). For a local replay, name the original ZIP archives as follows.

| Filename | UCI static ZIP |
|---|---|
| letter.zip | [UCI 59](https://archive.ics.uci.edu/static/public/59/letter+recognition.zip) |
| sat.zip | [UCI 146](https://archive.ics.uci.edu/static/public/146/statlog+landsat+satellite.zip) |
| robot.zip | [UCI 194](https://archive.ics.uci.edu/static/public/194/wall+following+robot+navigation+data.zip) |
| wifi.zip | [UCI 422](https://archive.ics.uci.edu/static/public/422/wireless+indoor+localization.zip) |
| image.zip | [UCI 50](https://archive.ics.uci.edu/static/public/50/image+segmentation.zip) |
| drive.zip | [UCI 325](https://archive.ics.uci.edu/static/public/325/dataset+for+sensorless+drive+diagnosis.zip) |
| wave.zip | [UCI 107](https://archive.ics.uci.edu/static/public/107/waveform+database+generator+version+1.zip) |

The first three belong under D. All archives are checked against length and SHA-256. A changed upstream archive must not silently replace the original. The actual host used Python 3.14 and NumPy 2.3.5. Either link both shared objects into T/libs or copy as shown. Run scoring only after validating the prediction lock. Scores are now public, so this replays the published observations.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B build_hia.py "$HEPTA" "$T/base" | cmp - hia_build.json
python3 -B build_more.py payoff "$HEPTA" "$T/pay" | cmp - payoff_build.json
mkdir "$T/libs"
cp "$T/base/credit.so" "$T/pay/payoff_range.so" "$T/libs/"
python3 -B payoff_native.py "$T/libs" | cmp - payoff_edges.json
python3 -B disc_oracle.py "$T/libs" | cmp - disc_tiny.json
python3 -B disc_fit.py "$D" "$T/libs" | cmp - disc_fit.json
python3 -B disc_freeze.py "$E" "$T/libs" | cmp - disc_freeze.json
python3 -B disc_bound.py "$E" "$T/libs" | cmp - disc_bound.json
python3 -B disc_access.py "$E" "$T/libs" | cmp - disc_access.json
python3 -B disc_order.py "$E" "$T/libs" | cmp - disc_order.json
python3 -B disc_score.py "$E" "$T/libs" | cmp - disc_scores.json
python3 -B disc_oracle.py "$T/libs" "$D" "$E" | cmp - disc_oracle.json
python3 -B disc_review.py | cmp - disc_review.json
python3 -B disc_cap.py | cmp - disc_cap.json
```

The final two checks need no raw archives. They validate the published totals, selected task summaries, support choices, original three-source preview, 112 intervals and eight paired displays. The maximin script also checks dual and primal equality and 2,625 small lattices. The first unsuccessful scoring attempt is recorded [here](DISCOVERY_REPLAY_ZH.md). Pre-score accessibility and post-score ceilings are separate diagnostics.
