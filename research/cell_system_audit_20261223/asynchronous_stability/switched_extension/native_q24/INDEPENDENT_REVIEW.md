# Independent static review — HIA switched Q24 microkernel

Reviewer: cell_research. This review reads source and retained execution receipts; it does not run the native library or reproduce the experiment.

## Finding

GO for the stated finite, nonnegative Q24 switching qualification. The HIA, independent integer reference, guard/rejection harness, common-window dwell example, and preserved build/qualification receipts are consistent. This is not an integration claim for CellPopulation/Agentd, a general quantized contraction theorem, a learning result, or RSI evidence.

## Checks

- All three exact buffer lengths are checked before input loads; operation and both unsigned coordinates are checked before any output write. The rejection block only returns `0xffffffff`. Valid calls write the complete 16-byte output. Disjoint valid buffers remain a caller precondition, not a proved property for arbitrary aliasing.
- The HIA performs `x >> 1` / `y >> 1`, checked additions and multiplication by two, then clips at Q. The reference instead expresses `(x + 4*y)//2` and its symmetric case; these are equal on integer inputs. Its oracle does not import emitted arithmetic.
- Accepted coordinates lie in `[0,Q]`; the largest preclip result is `5Q/2`, safely inside u64. Every output remains in-domain. Every one-step real-valued residual is in `[-1/(2Q),0]`; the difference of two such residuals has magnitude at most `1/(2Q)`. The amended contract states this correctly and retains `1/Q` only as a conservative generic two-sided bound.
- The exactly representable alternating two-cycle is correct. For the nonnegative trajectory compared with zero, downward rounding and clipping do not exceed the linear upper comparison. The weighted rows support q=3/4 for weights `(8,1)` and `(1,8)`.
- Eight dwell updates in a fixed version and the factor `8*(3/4)^8 < 1` agree. The delayed example uses one common three-state history window, reads `k-2`, and performs 24 updates per segment, representing eight `M+D_bar=3` blocks. Its counter and post-update window indices agree with the corrected theorem.
- The 200 grid, 256 random, 15 rejection, 64 cycle, 64 dwell and 96 delayed-dwell calls sum to 695. Full output parity, unchanged input/workspace and two-sided guard bytes are actually asserted. Rejection parity compares unchanged output as well.
- Build code pins B3 image, original driver and compiler source export before and after compilation. Python emits/validates source; B3 produces the numerical ELF object; the linker only links it. The retained receipts report build and qualification exit 0, 13,096-byte library, and 695 calls / 15 zero-write rejections. The timing fields are finite microkernel measurements, not application throughput.

## Identity and documentation amendment

The retained build source snapshot is the execution identity. The current source differs from that snapshot only in the contract wording listed below. Since `build.py` intentionally includes the contract in `SOURCES`, qualifying the old build with the amended working directory must fail the frozen-source check. Reproduce the historical qualification from its preserved `source_snapshot`; a new build may use the amended contract. Do not silently rewrite old build hashes.

```json
{
  "library_sha256": "1098795a821c3e4bab1e1b03ac7d55521633666c5ff8d2688656b1fa7e18b1a8",
  "current_source_sha256": {
    "CONTRACT_ZH.md": "1d13e9c95550ca72469999f5f521e37cfcf2f257ec95aab76636a75dadc77264",
    "EMITTER_ORIGIN.json": "768d301fb0b2e43c98d6134c5514d3a90b79c699c20ba9d899833eb61282dbdf",
    "build.py": "43b7763378467346b94cd637da9ffc740095842057831d1f2143e184a399d0fe",
    "cell_switch_q24.hepta": "766729b5b051775fb146ce1b02842a603c2da5964555e80bb784d672a3ad9841",
    "emitter.py": "a7db48980e851cfce1c913dfd73c500b3536cfb056e36e7673429bb88749d478",
    "generate_source.py": "d38ce5fc2774d970dda3c2e5941a0d62df5ff2a9d274d7236ba08c9e6163e64c",
    "reference.py": "edd509180d7e0d463aec57d9066558b8136d65bb71fc1d89618fc44b33655ef0",
    "verify_native.py": "97f0556ccce3289cc16abc4753279acf1bce081725a02bfc4ad4a435c7633328"
  },
  "changed_since_execution": {
    "CONTRACT_ZH.md": {
      "executed": "07cc8e99b06c8a250a80af116d563d2c88d67e9bef49bb6f5f7f3af167928813",
      "current": "1d13e9c95550ca72469999f5f521e37cfcf2f257ec95aab76636a75dadc77264"
    }
  }
}
```
