# Reproducing the raw-waveform analysis

Use Python 3, NumPy, SciPy and h5py. Start in this directory of a checkout. The two sibling paths in the example are part of the same commit or its pinned base. Space for the original NWB files is required for the midpoint and short-transition studies. Derivative checks, independent price-PDE results, alternate diffusion and internal-clock constructions have their own scripts.

```sh
export OPENBLAS_NUM_THREADS=1
workdir=$(mktemp -d)
ephys=../../hcsn_indexed_ports_20261130/lamperti/ephys
cp "$ephys"/{history_train,history_external,hazard_external,history_epfl,hazard_external_manifest}.json.gz "$workdir"/
python stopped_voltage.py "$workdir" "$workdir/results.json"
python weighted_endpoints.py "$workdir" "$workdir/weighted_results.json"
python path_law.py "$workdir" "$workdir/path_results.json"
python midpoints.py "$workdir" "$workdir/midpoints.json"
python rolling_scores.py "$workdir" "$workdir/rolling_results.json"
python short_voltage.py "$workdir" "$workdir/short_results.json"
python clock_inputs.py "$workdir"
python firing_clocks.py "$workdir" "$workdir/clock_results.json"
python flux_family.py
```

The evaluation scripts read their frozen published parameters from results.json alongside the source. Numeric durations are machine-specific. Result JSON files include per-donor details; window selections, raw hashes and upstream extraction rules are pinned to 978549db24bf0a352466b4b0bd95b0e50ec051f8. Midpoints and short-transition programs can fetch the public raw data. The rat archive contains two recorded cells. The mouse cohorts each contain one recorded cell per listed donor.
