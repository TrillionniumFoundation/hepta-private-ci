# Runtime and numeric contract

The package is hepta.Fp32Probe and the provider is heptaFp32InterfaceProvider, using QNN op-package interface 1.4.0. The explicit profile is CUSTOM_SCALAR_FP32, numeric value 3232.

Dense316Fp32 inputs are weight W[1,1,R,C], x[1,1,1,C], and bias[1,1,1,R], in that order. Output is y[1,1,1,R]. Supported shapes are R,C = 64,32; 64,64; and 28,71. All buffers use four-byte FLOAT32 elements. Each tensor independently supports flat DDR or VTCM memory; no generic Tensor, half-storage or half-arithmetic implementation is registered.

For each output row, the accumulator starts at positive zero. Columns advance in ascending order. Each multiplication rounds to binary32 before the separate binary32 addition, and the bias is added last. Compiler flags prohibit fast math, reassociation, FMA contraction and implicit vectorization. Actual frozen DSP machine code contains separate scalar sfmpy/sfadd. This is not an HVX/HMX implementation.

The HCSN forward uses 11 dense graphs: one 64x32, eight 64x64 and two 28x71. A twelfth affine graph checks binary32 granularity and an unfused multiply/add counterexample. ARM F64 state update, normalization and exponential functions remain unchanged. The model has 316 state values; this package does not claim that every model operation runs on the NPU.

All original numeric bounds remain: 1344 complete events, 14784 successful and profiled model dense calls, atol=rtol=3e-5, exact cursor/clock/receipt fields, unchanged parameter/fixture identities. The affine check must pass before the trajectory runs.

R4 requests QNN_PROFILE_LEVEL_BASIC, retaining the same real positive event-3004 gate. BASIC removes the request for per-node detailed profiling; it does not substitute host timing for accelerator timing.

The runtime verifies six original SDK libraries and the two rebuilt custom packages, including byte size and SHA-256. Their identities enter runtime_core. A failed profile or finite-output check retires the control object and cannot select CPU fallback. The output buffer starts with NaN sentinels, and every returned value must be finite. A real device execute must produce a bounded complete profile tree containing a positive type-3004 microsecond event. Host tests explicitly mark their profile synthetic.

One original absolute CLOCK_BOOTTIME deadline covers identity verification, runtime opening, graph building, affine qualification, every event, and cleanup. Synchronous QNN calls are not claimed to be forcibly abortable or to return by a hard deadline; late outputs are rejected. Passing requires known cleanup and return before the original deadline.

The nine arguments are --profile, --native-dir, --dsp-dir, --fixture, --phone-reference, --deadline-boottime-ns, --nonce, --self-sha256 and --output-dir. Profile must be CUSTOM_SCALAR_FP32. The caller owns transport/process/lock and session-domain guards. This standalone numerical probe performs no UI input and grants no ordinary App/HIA admission.

The metadata field hardware_precision_observed remains false: datatype declarations alone cannot establish hardware math precision. Source/ISA evidence, affine counterexamples, full numerical results and real profiling must be assessed together. R2 finalized all twelve device graphs but its first execute failed with official SET_PROFILE error 6006. R4's one-token BASIC change still requires a fresh device run; HOST success is not device qualification.
