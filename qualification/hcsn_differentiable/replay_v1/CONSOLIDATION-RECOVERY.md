# Consolidated CPU recovery input

The active workflow reads CPU-ARTIFACT-CONSOLIDATION-v1.json. Its original archive is already published at immutable commit 16d1daa65192b152b232d3536f0a87d1fea7b11f; size 11,397,159 bytes and SHA-256 37d387507ec150abfdad4065c23612e18fca6643d489f3555874c8e57a514b75 were independently checked. The historical CPU-ARTIFACT.json remains unchanged and its original missing-publication rejection test remains registered.

The active runtime is Python 3.12.3 / Torch 2.8.0+cpu / NumPy 2.3.5 / mpmath 1.3.0, as required by the original CPU-PROFILE.md, original derive_cpu_plan guard and unchanged original tests. The former workflow's Torch 2.10.0 pin contradicted that profile. Original archive/member/checkpoint/model-source guards and all replay workers are unchanged. Artifact publication does not itself qualify checkpoint continuity, independent training replay, scientific admission or production adoption; those retain their original execution gates and outcomes.
