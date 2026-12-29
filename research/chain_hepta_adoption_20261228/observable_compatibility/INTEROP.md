# Closed-loop tests on a fixed classifier

Use the projected DSADS windows, the three-person model in exchange, and tools/parameter_field/observable_readout.py from commit 1301606207b80cc445290ab14850603a9cb3af2a as SOLVER. Source and data digests are pinned. The two scripts do not download inputs.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -IB compatibility.py "$WINDOWS" "$MODEL" ../sufficient_statistics/merge306.py "$SOLVER"
python3 -IB ../statistical_factors/reconstruct.py "$PACKET_DIR" --npz "$NEW_FACTORS"
python3 -IB coefficients.py "$NEW_FACTORS" "$MODEL" "$WINDOWS" ../sufficient_statistics/merge306.py "$SOLVER" compatibility.py
```

Keep the new intermediate matrix file on the authorized device. Use complete synthetic log probabilities from the local classifier. Compare a 19-row training slice, all 3420 retained training rows and a signed axis basis. The second script compares three equivalent designs, eight fixed spectral truncations and two ridge scaling conventions. All evaluation uses 2280 previously observed rows.

Centering removes the score component common to every output class. A full-rank design identifies the centered field. Exact file comparison additionally uses the original column-wise mean across classes. If the top-two score margin exceeds the range of score changes on that row, its winner is preserved. Verify both decisions and serialized bytes.

When unit-intercept factors S and T are scaled by sqrt(m/n), the normal equations and sum-form penalty scale by m/n. One comparison uses 0.01n in place of the correct 0.01m on the same m rows. No qualification or activation results from these observations.
