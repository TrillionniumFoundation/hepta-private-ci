# Building the corrected joint HIA runtime

The checkout provides `unified3397-source` and `unified3397-runtime` targets for
the Int64 argument-order correction. The source contains 3,397 HIA functions.
Two actual cold builds produce the same 29 compilation units and the same
94 native products with identical executable modes.

## Build commands

The source phase uses Python 3 and its standard library. It reconstructs the
complete source, checks the whole parent inverse and runs the original complete
SSA, slot-bound, call-ABI and dense-source checks.

```sh
make unified3397-source
```

This writes `build/unified3397-source/source-inputs/out/aggregate.hepta`,
`source-admission.json`, `source-gates.json`, `function-provenance.json`,
the complete compressed source and the top-level `report.json`.

Native compilation requires Linux x86-64 and the exact stack compiler and
Image16 session linker listed below. Supply their paths explicitly:

```sh
make unified3397-runtime \
  UNIFIED_COMPILER=/path/to/stack-module-compiler \
  UNIFIED_LINKER=/path/to/stack-linker-session
```

The native target reconstructs and verifies its own complete source, then
compiles and links two fresh images. Its default output is
`build/unified3397-native`. Each target requires a new output directory so that
an earlier run and any failure evidence remain intact. Override
`UNIFIED3397_SOURCE_OUTPUT` or `UNIFIED3397_OUTPUT` for another execution.

The same entry can be called directly:

```sh
python3 -I -S -B tools/current_runtime/int64_lowrank_argument_r150_v1/portable.py \
  --compiler /path/to/stack-module-compiler \
  --linker /path/to/stack-linker-session \
  --output build/unified3397-another-run
```

The compiler and linker are build inputs. Their complete file sizes and SHA-256
values are checked before they execute.

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| Stack module compiler | 729,088 | `b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f` |
| Image16 session linker | 450,560 | `63ccc847f9e0ae61f2642922d8023e3e75d71ae5a37d66d7a994ee009947fc68` |

## Exact source and native identities

| Product | Bytes | SHA-256 |
| --- | ---: | --- |
| Complete HIA source | 11,127,081 | `a38b5f15071959f8b092a04730012ce0266d1ab084c535908c036c7749305569` |
| Native executable, both builds | 12,533,760 | `37a0ae3f3efbc56c7343628eefe16fc4e7feaa8ba4e0c40f97f25c65c7bd95b3` |
| Complete 94-product inventory, both builds | 13,824 | `98dd74419a2482e956295b6f2de8f50ad2e27c0388e2fca8e9b27867d02a88ed` |

The native executable is at `cold/native-first/heptatorch`, with its second
independent build at `cold/native-second/heptatorch`. Each directory also
contains `build.json`. The two complete inventories are at
`cold/native-first-products.json` and `cold/native-second-products.json`.
The outer `report.json` has status
`PASS_PORTABLE_SOURCE_AND_PAIRED_NATIVE_BUILD`; `cold/report.json` retains the
full partition, compilation, linking, process and product evidence.

## Source change and verification

`ranknmm_restore_v1_previous_argument` now delegates Int64 operands of rank zero
through four to the complete previous Int64 argument handler. Higher ranks
retain the existing complete rank-N descriptor route. All other 3,396 complete
function bodies are byte-identical to the parent source. The full source
inverse, original 170-function Int64 admission closure, both operand admissions
before allocation and all original source checks pass. The maximum SSA slot
remains 1,504 within the original 2,048-slot bound.

The separate [complete boundary proof](../reports/int64_lowrank_argument_r150_v1/boundary/proof.json)
checks 14 input cells and 22 path leaves across complete unsigned argument
domains. Its six semantic mutation controls are rejected. Valid tensor/Owner
state remains an explicit premise. For combinations containing both an invalid
dtype and invalid geometry, the restored kernel follows its original dtype-first
error order; that intentional behavior is recorded in the
[source admission](../reports/int64_lowrank_argument_r150_v1/source-admission.json).

The native build reuses every byte of the original cold controller's native
partition/build/check block. Its original compiler object checks, complete
source bodies, stack budget, process exits, output EOF, cleanup checks, product
hashes, modes and post-build input/product rereads remain active. The complete
paired [execution report](../reports/int64_lowrank_argument_r150_v1/portable/actual/report.json)
and [independent complete readback](../reports/int64_lowrank_argument_r150_v1/portable/complete-readback.json)
record the observed run.

This portable source phase checks the complete fixed parent source and the
single-function change. It does not execute the historical cold controller's
earlier source-producer prefix or regenerate every ancestor producer. The
reports record that distinction explicitly.

## Runtime qualification

The successful build establishes source reconstruction and native reproducibility.
Numerical and resource regression on this exact `a38b5f15…` / `37a0ae3f…` pair
is tracked independently. The
[earlier 64-case qualification](../reports/combined3397_original64_scoped_r150_v2/qualification.json)
belongs to source `dd5b20e3…` and native image `e60c66ed…`; its numerical results
are not transferred by this build.

The default build target and its promotion gates remain as declared in the
Makefile. The 3,397-function count is the HIA implementation size. Full PyTorch
operator coverage and the remaining subsystem gates are recorded in
[the acceptance ledger](../compatibility/full-acceptance.json).
