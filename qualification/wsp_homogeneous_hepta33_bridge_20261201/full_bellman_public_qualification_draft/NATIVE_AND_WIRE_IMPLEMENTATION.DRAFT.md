# Source-only native and independent wire implementation

Status: DRAFT. No fixture preparation, reference calculation, Rust compilation or native execution occurred while authoring this source.

## Returned arithmetic cost correction

The predecessor exact_reference.py at 0cac470f90227dfd0e8a4c890240e35030b92e0d increments exact_returned after its post-return Fraction bit gate. The new version increments it immediately after preserving the returned result. A refused returned Fraction is therefore counted as completed arithmetic and remains in the prefix. Success-path mathematics, operation sequence and fixture cases do not change.

## Native entry

main.rs is the unique future standalone entry; its exact interface is:
`ELF --case NAME --input CASE_DIR --output NATIVE_DIR --model-sha256 HEX64 --public-sha256 HEX64 --state-sha256 HEX64`.

The ordinary owner must authenticate prepared input and source whole bytes. This native entry does not implement SHA-256 or take authority from embedded capsule pins. It receives three expected source pins from that owner, retains both exact input files before typed decoding, and the independent comparison later checks the full embedded capsule and root words against the previously authenticated prepared files.

Exactly one full-function library compile is performed. Its returned Program/CompilePrefix/Budget are encoded immediately into COMPILE_RETURNED.bin before evaluation. If compile returned Err, that original prefix and result are retained and evaluate is not invoked. Exactly one evaluate follows a successful compile; its complete returned Program, compile/evaluation prefixes, original inputs and cumulative Budget are encoded in RETURNED.bin before any posterior success gate or extras.

These are two writes of observed objects, not two compiles/evaluations. Codec writes, fsync and both whole byte archives belong in the ordinary owner cost and artifact capacity. Each codec result and exact current raw header/payload are retained. A parse result records its original typed payload and cursor rather than rounding a parsed scalar to JSON.

One complete native grammar readback of RETURNED.bin follows. Case B additionally consumes the fixed length-minus-one prefix through a bounded Read adapter, then exercises the previously specified nonfresh writer magic_confirmed=1 and reader parsed_bytes_in_current_payload=1 refusal. These do not perform mathematical operations; zero IO counters and original preloaded fields are checked after complete results/prefixes have been retained. No previous primitive control is rerun.

The extra85/fee module is a separate author's DRAFT dependency. Its six successful feature calls, one 953-limit refusal, one homogeneous refusal and two fee guards are still subject to the final jointly frozen source closure. main.rs uses its agreed run_extras signature and Debug return. A successful native result deliberately leaves independent_reference_accepted=false.

Output ownership is acquired only by the successful create_dir in this invocation. A rejected existing directory is not modified even to append a failure record. Errors retain NATIVE_RESULT.json when the invocation owns that output, plus a complete stderr error observed by the ordinary owner. A killed/unknown process cannot promise a completed current in-memory evaluation prefix; the already-fsynced compile snapshot and observed files remain the available prefix, and the owner must not promote unknown cleanup or rerun.

## Independent wire parser and comparison

wire_readback.py implements the published wire grammar independently with struct, integer and Fraction operations. It keeps exact u64 words, rejects nonfinite decoding, noncanonical dyadics, repeated map keys, invalid ordered frame identities, resource caps, bad footer census and trailing bytes. Each raw frame slice is pinned/retained in the journal before parsing; the complete original wire is preserved by the native phase. It never reconstructs a native executable Program.

Only after the independent reference has completed does the comparator derive candidate action/outcome paths and check a bijection to the reference's independently generated paths. It checks all controllers, legal masks, all legal Q values, lowest-ID winners, exact chart/mass/b values, fees and full RN fee traces, edge identities, child branch values, fee times child b and cumulative action values. It also verifies compile/returned-book duplicate retention, every declared source pin and all false authority fields. Intermediate shared forecast coefficients are retained and checked against the compile copy; their effect is tested through every actual terminal value, not through additional coefficient oracle calculations.

Case B's already-computed records additionally check the declared zero-chart path, lowest-ID zero tie, swallowed tiny READ fee, mass/b mismatch and nonunit branch-b sum. These comparisons perform no additional Bellman call. Every comparison's current actual/expected record and counters precede any mismatch assertion.

The codec's generic 512 MiB cap stays unchanged. The combined public task's proposed 128 MiB artifact and 300 CPU/600 wall envelope are not yet frozen: the precise fixture-specific retained object/JSON volume, compiler closure, other references, source pins and ordinary owner remain to be assembled and reviewed.

The agreed extras call receives the existing NATIVE_DIR root; controls.rs alone creates its extras subdirectory. The combined reference invokes reference85.qualify_case in the same Python reference process, passing original six input byte objects, NATIVE_DIR, a fresh CHECK_DIR/extras output, and a zero-argument callback adapted to the reference phase budget. There is no extra native or Python scientific process.
