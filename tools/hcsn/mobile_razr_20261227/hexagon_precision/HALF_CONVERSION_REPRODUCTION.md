# Half conversion audit reproduction

**half_conversion_reproduce.py** provides the complete NumPy/ctypes runner for the retained HOST-only conversion evidence. The original one-off Python command was not preserved as a file. This is a newly materialized equivalent reproducer, not a claim that the historical Python source was recovered. The original C wrapper, the exact header used, and the historical result JSON remain independently pinned.

## Exact repository include path

Repository: TrillionniumFoundation/hepta-private-ci, inspected mobile commit **6e9f04f982ded2696281fae86627946d45a00d6f**.

The wrapper includes source-r5/lsq_half.h. Set its compiler include directory to:

~~~text
<repository>/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_qnn_fp16_r5
~~~

The header itself is therefore:

~~~text
<repository>/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_qnn_fp16_r5/source-r5/lsq_half.h
~~~

## Run

With Python, NumPy, and a host C compiler available:

~~~bash
python3 -I -B /absolute/path/half_conversion_reproduce.py \
  --candidate-root /absolute/path/hepta-private-ci/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_qnn_fp16_r5 \
  --output /absolute/path/new-half-conversion-result.json
~~~

Keep half_validation.c and half_conversion_validation.json beside the runner, or provide their paths through --wrapper and --historical-result. The output must be a new file. A --describe invocation verifies the input pins and prints provenance without compiling or running the conversion tests.

The equivalent compilation command is:

~~~bash
cc -std=c11 -O2 -fno-fast-math -fPIC -shared \
  -I /absolute/path/hepta-private-ci/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_qnn_fp16_r5 \
  /temporary/directory/half_validation.c \
  -o /temporary/directory/half_validation.so
~~~

The runner copies only the pinned C wrapper into that temporary directory. This prevents a different source-r5/ directory beside the wrapper from taking precedence over the requested include directory. It removes its temporary C copy and shared library on exit.

## Retained evidence and procedure

| Input or result | Bytes | SHA256 |
|---|---:|---|
| half_validation.c | 308 | d580c4a6e4755f6b9aa0157765e9c13e1c6d077290a0036dcb97a831d23ba1a4 |
| source-r5/lsq_half.h | 1,329 | 7cd1cf7118b269b96cb08fdac6468df327a04370e8ab76809d61a434517d8680 |
| half_conversion_validation.json | 277 | 0274ea5cbbce560fbf3bf8bd620fd7e1849b54c1a2e769149add979de2f1a98f |

The first check visits all 63,488 finite binary16 encodings and compares the C conversion's binary32 output bits with NumPy's conversion. The second draws 1,000,000 binary32 bit patterns using np.random.default_rng(20261231).integers(0, 2**32, size=1000000, dtype=np.uint32), excludes exponent-all-ones patterns, and compares the C and NumPy binary16 output bits for the remaining 996,090 finite inputs. Finite inputs that overflow binary16 are included; their infinity outputs are compared. NaN payload behavior is outside this finite-input evidence.

The retained historical result reports zero mismatches for both checks. The reproducer returns success only if it also recreates the exact 277 result bytes and their retained SHA256. Writing this reproducer did not rerun the million-case conversion test; only its syntax, pinned inputs, and RNG finite-input count were checked. These are host arithmetic tests, not evidence of Qualcomm HTP execution, application UID qualification, model accuracy, or thermal performance.
