# Integer video delivery: source reviewed, bulk execution pending

This directory contains the reviewed integer binary32 mixing kernel, verified transport, and complete 34-window delivery reducer. The runtime modules are published in consecutive commits; use the completed three-module publication and its recorded identities.

The complete immutable source packet is retained verbatim in `SOURCE_ONLY.original.packet.json`, including `SOURCE_LITERALS.py`, all source pins, the original export index, invocation contract, and static review. The literal table embeds exactly the three separately published runtime modules and has no numerical invocation. The root review independently checks both source-literal maps and all 29 members of the original export archive.

The export produced 7,962,416 bytes across ten private inputs in one loader call with zero numerical calls. The full private payload is retained in Library file `libfile_fde3_f-8a05f8f3e3b881918431ccf85013b85d_8da960a3c0b48191a74898256d846263`; public source contains identities, not those raw private inputs.

The proposed delivery performs 417,792 exact dyadic mixtures and one binary32 ties-to-even rounding per output. It retains a separate complete 1,671,168-byte output and all 34 window aggregates. The established ideal-family regret bound R becomes R + 2^-23 for the rounded family under the stated support and utility assumptions.

The original selected portfolio and optimizer result are inputs; this delivery does not rerun portfolio optimization. Physical execution cost remains unmeasured. The data are the original overlapping observed windows, without an independent held-out claim. The HIA integer ABI is a design mapping; native HIA execution remains unverified.

Root source/export checks passed after correcting the root verifier's initial omission of the valid `SOURCE_PINS` assignment. Both the failed first verification and corrected verifier are retained. Numerical execution still requires its separately frozen physical owner and request. No bulk run, kernel qualification, provider execution, or model training is claimed by this source publication.
