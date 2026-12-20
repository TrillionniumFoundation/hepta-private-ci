# Affine identity export: result and reproduction

The four original source/protocol files are preserved byte for byte. Their
`PRE_EXECUTION_REVIEW` / 未运行 language records the historical pre-run freeze.
The completed evidence is `RESULT_V1.jsonl` and the archived original `run-v1/RESULT.json`.

## Recorded first execution

- Original result SHA-256: `7a1e0df6fbc68ffd51bf16117922ff16f39e3ba1dce1ce6a144d8f18853a3e72`.
- Freeze SHA-256: `cc0e4500a7a491c23bd311da618649290799ab11827baac3b520ed6d1b4ae53e`.
- UTC interval: 2026-12-20 07:46:04.969699 to 07:46:23.349652.
- PASS: 11 cases, 2,139 inputs, 2,139 calls to each of dot/clip/logits; 6,417 total.
- 33 rejection cases added zero native calls. Source/input/native pins were unchanged.
- Observed wall time 18.380060493 s; process CPU time 17.386850943 s.
- Python 3.12.16, NumPy 2.3.5, Linux x86-64, glibc 2.41; thread environment below.
- No training, confirmation labels, new native build, production manifest or owner/issuer change.

## Meaning and limits

The reference is the exact rational interpretation of a direct binary64 affine head
on its declared finite coordinate box. W=QI and zero hidden bias give exact H=F.
Per-output bounds include bias, coefficient and input quantization; hidden rounding
must not be counted again. Actual NumPy/BLAS differences are retained observations,
not a universal floating-point error bound. Same-clip comparisons use the same
[-8,8] clip on both sides; the production owner clip was not executed.
The selected 11x2 post-warmup head used R=1 and 2,093 fixed points, including all
2,048 corners. Its source SHA is selected before this run in the archived input record.
This domain does not cover the original unbounded Gaussian/Laplace distribution.
Both outputs have bound 38448290481745/72057594037927936; observed rational maximum
28533358478929/72057594037927936. No label loss, efficacy or argmax claim follows.
Its declared dense terms per row increase from 22 to 143. All cases sum to 308,325
source versus 4,755,994 native dense terms, excluding bias. These are a declared
arithmetic convention, not physical cost, energy or an implemented sparse speedup.
The restore is same-process disk load/rederivation. Caller-retained expected identity
is required; consistency hashes do not establish production authority or custody.

## Reproduce from the complete evidence archive

Extract `Hepta_Affine_Identity_Export_Evidence_20261219.tar.xz` to a new directory.
It contains all original rows, artifacts, manifests, logs, four inputs, frozen sources,
repository dependencies and the exact three pinned native shared objects and sources.
Check every size/SHA against its `FILE_MANIFEST.json` before execution. Use a compatible
Linux x86-64 environment with NumPy 2.3.5; the checker records the installed version,
but does not itself enforce NumPy 2.3.5. Set these paths to absolute local paths:

```bash
archive_root=/absolute/extracted/affine_export_qualification_v1
output_dir=/absolute/new-affine-replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 \
  "$archive_root/candidate/research/seven_cell_audit_20261219/affine_export/check.py" \
  --repository "$archive_root/dependencies/repository" \
  --inputs "$archive_root/inputs" --native-sources "$archive_root/dependencies/native-sources" \
  --libraries "$archive_root/dependencies/libraries" \
  --freeze "$archive_root/evidence/SOURCE_FREEZE_V1.json" --output "$output_dir"
```

The output must be new and outside the immutable source/input/repository directories.
The fixed process limits are 120 CPU seconds, 768 MiB address space and no core dump.
Keep any failure output. New times and observed BLAS values may vary; no rerun was
performed for this read-only review or packaging. The original result remains intact.
