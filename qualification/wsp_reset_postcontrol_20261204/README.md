# Reset quadrature diagnostic readback correction

The completed Reset numerical worker was rejected by its outer evidence
decoder. This qualification supplies a narrowly scoped decoder and a read-only
postcontrol over the preserved original evidence. It does not rerun numerical
science, replace a model, or rewrite the original failed job.

## Observed defect

The original supervisor accepts canonical finite MP tuples with at most 535
bits. Its own pinned mpmath 1.3.0 `quad` temporarily adds 20 precision bits,
restores caller precision, then returns `(+v, err)`. The returned value is
rounded, while the diagnostic error estimate can retain the guard bits.

All 46 offending tuples in the actual 187 records are diagnostic estimates;
their maximum bitcount is 555. No scientific gate operand requires the wider
format. The relevant installed `calculus/quadrature.py` is 42,432 bytes,
SHA256 `9fe6afb52f04e377e857ee6daf99687e03816a2314604f0026341c588f5070a9`.

The exact diagnostic exceptions are:

| Complete record phase | Exact nested location | Declared precision | Limit |
| --- | --- | --- | --- |
| `positive_bin` | `positive_quadrature.reported_error_estimate` | 80/269 or 160/535 | 289 or 555 bits |
| `stationary_normalization` | `integral.reported_error_estimate` | 80/269 or 160/535 | 289 or 555 bits |
| `ordered_killed_survival` | `integral.reported_error_estimate` | 80/269 or 160/535 | 289 or 555 bits |

Path matching uses actual key segments. A key containing `/` cannot
impersonate a nested path. The canonical mantissa, exponent, zero, integer
type, special diagnostic and deadline conditions remain enforced. Ordinary
values still use the original `mp_value` decoder. Every numerical comparison
still uses the unchanged `numerical_gate` and original threshold.

## Completed readback

The new process verified the original eight numerical/runtime source files,
two control sources, exact plan, Python binary, all 87 mpmath source files,
distribution metadata, original completion chain, and every worker file.
It then executed the original 187-record layout and 3,485-gate validator,
with only `validate_lossless` replaced. Scientific arithmetic is independently
rechecked with Python `Fraction`, using the original saved values.

The loader compiles the exact verified source bytes directly, binds file
descriptor identity before and after reading, and ignores adjacent cached
bytecode. The original supervisor `main` is never called. The original
monotonic origin is derived from the SHA-pinned worker argv only for checking
historical publication clocks; the new process has its own deadline.
Temporary files and cache probes use a new task-owned resource directory.

| Evidence | Actual result |
| --- | --- |
| Original H job | `1a23fde5dd8-e37d-83e8`: failed, exit 2; preserved |
| New postcontrol H job | `1a2402124a1-e37d-87aa`: succeeded, exit 0, complete durable output |
| Record / gate readback | 187 / 3,485; no failed gates |
| Original physical worker files | 191; every byte hash unchanged before/after |
| Tuples | 39,062 ordinary, 92 diagnostic, 46 above the ordinary limit |
| New computation | 0 MP kernel calls, 0 model forward/backward, 0 training |
| New process cost before receipt | 0.561727656 s wall, 0.523174292 s CPU |
| Actual cgroup | 1 CPU, 1 GiB |

`POSTCONTROL.json` is the exact 43,756-byte receipt with SHA256
`7e80a1c7e451c889e561bfc1ad1464cfe738c5121c390eb83bdd0b5690cafaef`.
`H_TERMINALS.json` retains both the old failed and new successful authoritative
terminal records. `EXECUTION_REQUEST.json` and `POSTCONTROL_SOURCE.json`
identify the actual invocation and prospective source freeze. The executed
postcontrol source SHA is
`b8d064fc56fbae86a59eb67cc7de57998ac95ddbb688be38a14f8d8f97202b58`;
the codec SHA is
`4a99b35f7806913c7db9945e3c3127143bcd44759c964791d92b9c1d87b97455`.

## Regression controls

Run from this directory:

```sh
python -B -m unittest -v test_lossless_codec.py test_postcontrol.py
```

All 18 tests passed on the local Python 3.12 runtime. The full preserved-run
postcontrol ran separately on the exact original Python 3.14.4 runtime.
The tests include the actual 555-bit failing record, 556/290-bit rejection,
wrong phase/precision/path, path-key impersonation, canonical scalar cases,
unchanged numerical gate, deadline propagation, exact historical argv,
nonfinite clocks, stale pyc, wrong SHA/size, symlink/hardlink/mode rejection,
and same-byte inode substitution during open. The original source and
actual failing record are included under `original/` without byte changes.

The repository's `just fmt` was attempted; this execution environment has no
`just` command (exit 127). No Rust production source is changed by this bundle.
The archived original Python sources intentionally retain their exact bytes.

## Scope

This is a separate postcontrol result. The old job remains failed. The result
does not make the quadrature error estimates rigorous outward integral
enclosures. It does not establish neural task improvement, trading return,
global NDU optimality, all-state stability, or admission of an edited model.
The numerical qualification belongs to the specified stochastic Reset graph;
it is not the live Laya architecture or a qualification of the periodic
BoundaryEncoder implementation.

No original evidence tree, running service, online checkpoint or order path
was modified. The full readback requires the pinned original evidence on the
named host; the portable regression tests need only this directory.
