# Current HeptaCompute qualification

The configured ROG worker's installed `hepta-compute` was used to evaluate Colab
and Kaggle CPU eligibility through the normal router. Both durable read-only jobs
completed with exit0 and complete durable logs. No cloud allocation, plan or
scientific task was attempted.

At the recorded observations on 2026-12-17, all three configured Colab accounts
reported `AUTH_KEYRING_LOCKED`; all three Kaggle accounts reported `HTTP_ERROR`.
These are worker/account readiness failures, not failed scientific experiments
and not evidence that every possible HeptaRuntime cloud route is unavailable.
The standard pocket4 executable path was also not readable as an installed
regular router file. `READINESS.json` preserves the exact requests, original job
identities and results, with no credentials.

The current small source-level and HIA checks continue on the primary CPU. Any
substantial new experiment must re-evaluate an available supported route, freeze
its source/data/budget and use the original plan/execute/inspect/collect identity.
A keyring lock is not bypassed or treated as permission to extract credentials.
Existing frozen research runs are recovered under their own original contracts.
