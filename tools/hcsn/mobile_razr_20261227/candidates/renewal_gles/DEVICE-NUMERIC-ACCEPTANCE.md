# Actual Adreno numerical acceptance

The frozen standalone DEX ran once on the connected razr's Adreno 830 in an explicitly named shell numeric process with an offscreen EGL pbuffer. It created no Android virtual display, launched no App UI, injected no input and did not select a business provider. The ordinary Hepta 019 APK and its model configuration were unchanged.

The exact original numerical JSON is published alongside this note, SHA-256 `8d9b1ab9730b069cb7ef04f92e4ed72f4dacf08cee51b1afefb7543e0d5f660c`. The private operator report, including pinned inputs, global operation lock, unchanged phone epoch, installed APK identity, original command receipts, before/after busy-domain observations and exact staged-file removal, is SHA-256 `f47071ea2cb84250886c346290069cfddc5348738898a6d257ab82b433cead05` (164,608 bytes).

| Measurement | Actual original result |
| --- | --- |
| Complete synthetic events | 1,344 |
| Scalar comparisons against retained F64 reference | 557,760 |
| Completed Adreno dense dispatches | 13,440 |
| Maximum state absolute error | 7.524128564639909e-8 |
| Maximum feature absolute error | 4.680712675231291e-7 |
| Maximum output absolute error | 4.044109704892662e-7 |
| Exact receipt frontier and physical clock | Passed |
| Whole probe duration, including loading and reference comparisons | 7.789488174 seconds |
| Largest measured event duration | 18.813594 milliseconds |
| Owner-thread resource close | Passed; cleanup known |
| Temporary device files | Three exact staged artifacts removed after confirmed exit and hash readback |

These timings describe this synthetic validation process, including synchronization and comparisons. They are not isolated kernel throughput, energy measurements or App response-time benchmarks. No hard driver-interruption timeout is claimed.

The kernel uses FP32 matrix arithmetic and F64 state/nonlinear updates. The 37,380 F32 plus 30 F64 parameters were not trained or edited by this port. The original numeric32 encoder and seven-family research readout have not been qualified as a phone policy. In particular, old phone feature 0 (`intent_known`) must not be wired into the research stem's receipt coordinate: that would incorrectly manufacture success facts. App UID/shared-context integration, typed feature and action mapping, independently accepted state adoption, training data and held-out phone task performance remain open.

The published build recipes preserve the qualified laboratory paths and exact dependencies. This directory is a source and evidence snapshot, not a standalone clean-checkout build; the retained baseline and authorized toolchain inputs remain necessary. The README device banner and this acceptance note are later documentation additions; the frozen HOST manifests describe their original files.
