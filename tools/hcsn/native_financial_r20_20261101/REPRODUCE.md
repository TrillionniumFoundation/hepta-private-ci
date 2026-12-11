# Reproduction

Use Python 3.12 with NumPy, SciPy and mpmath, and Rust 1.95.0. The recorded local dependency selector was `PYTHONPATH=/tmp/hcsn-mpmath`; an ordinary installed mpmath is equivalent dependency setup. Pass the path to rustc 1.95.0 explicitly; the build receipt records the selected compiler and exact working source.

From the repository root, use a fresh destination:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.native_financial_r20_20261101.verify \
  --rustc "$(rustup which --toolchain 1.95.0 rustc)" \
  --output /path/to/new/native-financial-replay --namespace 202011017
```

The verifier uses actual compiled Rust for every parameter tuple and CDF argument. Reference matrices are never candidate inputs. Reusing the recorded namespace is an engineering replay, not new independent confirmation. The working sources are formatted for this repository and the verifier uses the same exact, bundled R12/R11 reference inputs under `reference/`. The original sources with any changed bytes are preserved as adjacent `.txt` files; the original freeze, receipts, and raw arrays are unchanged. `--formal` remains reserved for the original published source identity. Original raw arrays are deterministic gzip, and their uncompressed identity is recorded in `confirmation_01/SUMMARY.json`.
The historical `BUILD.json` receipts are stored byte-for-byte as `historical-build-receipt.json` so they are not interpreted as Bazel files. Newly generated receipts keep their original names in the separate output directory.

The numerical module is also importable by the R20 live owner. There the compact financial model file contains only the schema and three physical parameters; no Q, E, prior or successor states are supplied to that model constructor. Qualification of that actual persistent composition has its own source freeze and crash campaign.
