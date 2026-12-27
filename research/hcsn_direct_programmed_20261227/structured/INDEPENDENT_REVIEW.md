# Independent structured-execution review

The reviewer examined the three new files before any three-size structured GPU evaluation. The original compiler, runtime, evaluation, upstream HCSN implementation and parent weights remain unchanged.

## Frozen fully-factored v2 sources

| File | SHA-256 |
|---|---|
| compile_structured.py | 4e75bf6f99a6262808ad0b12d2b65059040c2e33aa9dc881b31c0785cdccd0ce |
| structured_model.py | 5d325f43e7328be6256e24fe35e079e3960f84f940ff34e8fb8f8f3fa6e4f466 |
| qualify_structured.py | 70ab95f9ae2cd5283634dca75bdc63c564bcd09c0a9e2039b3bb3741cd22f53c |

The DCT normalization, positive column roll, negative row roll and alternating sign agree with the original dense Linear convention. The exact real-arithmetic factorization does not imply bitwise equality to individually rounded FP32 matrices.

## Concrete defects corrected before execution

The first loader trusted self-described factor inventory and dimensions. The frozen loader derives the exact preset, canonical dynamics configuration, names, shapes, types and parameter/byte counts. The compiler checks all parent matrices, heads and biases against the declared analytic construction. The bounded immutable NPZ read rejects duplicate members, compressed members and member sizes inconsistent with the admitted layout.

The initial qualification checked only the patch's parent identity. It now validates the complete patch schema, parent manifest/head/basis, source identities, gamma fields, three target rows, protected axes, exact head shape and actual changed count; resolves relative paths; and restores the original head if forward evaluation raises. Fixture identity and execution sources are recorded separately from factor construction.

## Actual review checks

- AST parsing of all three frozen files passed.
- Compiler and validation helpers imported in the local environment without Torch.
- One negative-profile regression changed the valid tiny profile's dt_min from 0.05 to 0.06. It was rejected with `Unsupported structured dynamics profile`.
- Exact factor inventories give 3,663 F32 scalars for tiny, and 122,916 / 282,666 / 414,770 for the three requested parent scales.

The five-trial timing protocol alternates order on the same process, device and fixture after warm-up. It can support a narrow execution comparison only. Numerical tolerances were not changed by the review. Actual GPU outcomes are separate records under this directory; no GPU result or speed benefit was inferred by source inspection.

The local environment briefly went offline after edits. On recovery, the root read and parsed the frozen files and independently matched the hashes above. No remote source file was modified by the reviewer; the root uploaded the matching v2 archive after the first missing-dependency attempt had a confirmed terminal failure.

## Separately reviewed hybrid execution

The actual v2 result failed its full hidden gate. A subsequent forward ablation
retaining the original dense out matrices reduced the 0.1B hidden discrepancy
from 0.00378109 to 7.48783e-6; the alternate-state discrepancy fell from 0.02618175
to 3.14671e-6. The opposite ablation, retaining only the low-rank out path,
preserved the larger discrepancy. These are diagnosis results, separate from
formal three-size qualification.

The corrected execution mode is explicit: fft_dense_out. The frozen original
compiler and structured loader above remain byte-identical, preserving factor
identities. New hybrid_model.py reads exact parent out tensors, checks complete
identity/config/shape/file bindings, and loads the original Linear modules.
It records parent references and additional payload bytes, unused base gains,
and actual registered tensor/storage counts. It creates no duplicate weight
files and performs no fitting.

| Revised file | SHA-256 |
|---|---|
| hybrid_model.py | 89a88f07b73dc55781a9ce2b2037e5b8418a109c8385aa204b44a858838543f1 |
| qualify_structured.py | b718682fef4299df5662e1233b33ad5b3db04f6280fc9625765c9051c5713a6f |

AST parsing and Torch-free module import passed. Comparison to the retained
v2 source archive confirmed every existing protocol value, tolerance, warm-up
count and timing trial count remained unchanged. Two additional semantic-lane
checks cover all 32 coordinates under both initial states, with the original
dense evaluation's 1e-4 threshold. The reviewer did not run GPU qualification;
its actual outcome belongs to the separately retained execution reports.
