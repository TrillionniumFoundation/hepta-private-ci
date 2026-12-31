# Independent local replication of the frozen HCSN asynchronous experiment

The local-v2 run completed once with exit 0: 26 coordinate events, 29 complete point evaluations, two epochs, and a final standardized root-distance upper bound of 2.2009087678650662e-14 against the common 1e-10 threshold. Complete owned-child cost was 21.556816 CPU seconds, 26.447008529 wall seconds and 19876 KiB peak RSS.

The source transition changes only the provider-policy label in the protocol and its matching validation expectation. Thirty-one of the thirty-three frozen source files are byte-identical. All numerical equations, dense A entries, target, schedule, rounding and stopping rules are unchanged. Both original and new stub qualification passed 8 cases without a numerical import. The independent result review checked all mixed historical states, event updates, exact grid points, observation bounds, resource identities and final posterior with rational arithmetic.

This run followed normal HeptaRuntime cloud admission attempts. The requested Colab account had no ready capacity; explicit account plans reported inconsistent capacity observations, and all three configured Kaggle accounts failed authentication. No cloud execute operation was issued for this request. A separately named, separately frozen local transport was then admitted and executed. The cloud rejection is not a claim that Colab generally cannot run this workload.

While this work was in progress, another workflow published the original successful Colab run at `2da669945b4c58f18825242166d84dc0fb23ea94`, with the same 26 events, 29 points and exact final posterior. Its CPU/wall were 12.715542/12.905510705 seconds on different hardware. This local run is an independent replication, not the repository's first actual execution. No cross-hardware speed ratio is reported.

## Reproduction and scope

`hcsn_portable_local_once.py` is the exact executed local bundle, renamed for clarity without changing any bytes. Its historical internal filename mentions Colab but its request and provider policy explicitly identify local-v2. The bundle contains the source, frozen manifest, qualification evidence and admission record. Run it once from an empty working directory on Linux with Python 3.12 and mpmath 1.3.0. Its create-only output directory prevents overwriting a previous execution. The original authorization identity remains historical provenance; a new external or production launch requires its own normal admission.

`LOCAL_ASYNC_EVIDENCE.zip` contains the recorded outputs and independent review. `SOURCE_TRANSITION.json` and `TRANSPORT_ONLY.diff` document the exact change. Published review prose substitutes “区间证据” for an older term; executed code and result bytes are unchanged.

Seven owners are logical coordinate owners in one process. The result establishes the declared bounded-delay asynchronous mathematical execution, not physical decentralized training, LLM weight identification, trading profitability, or a native HIA implementation. The same-condition synchronous and structural baselines are added separately.
