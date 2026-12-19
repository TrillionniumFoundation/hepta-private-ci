# Decoder affine repair — separate CPU execution contract

Protocol ID: `decoder-affine-repair-cpu-v1`. This document freezes an explicit CPU implementation before its first scientific execution. It is a device-contract amendment to the original decoder-affine experiment; it does not change the scientific method or overwrite the original CUDA files.

## Bound original inputs and scientific protocol

The complete original scientific protocol remains normative at `../PROTOCOL.md`, Git blob `7d298d62195ac795eae66fb872d470b113a67630`, SHA256 `b32af0d66d418632f1220d7aebee71892a6303519db806a671d14950217adac8`. The unexecuted original CUDA runner is Git blob `1db2d3e6c8f89126cfeafd2a37821f84b8969fb7`, SHA256 `23653231750478ca61d8b911d7886b41cc480082d0cf38ffef0bbf203910c08b`. The unchanged streaming ridge implementation is SHA256 `319064829c32bca46e9f259614d9dd607fd026eaf901b382d7ac267f3e15faec`. Every original base/residual source, result, manifest, and checkpoint binding remains identical and is verified by the runner. The same 27 frozen runtime inputs remain the admission basis, with this source and protocol explicitly substituted for the prospective CPU run.

The original CUDA decoder task has not executed. The independently registered lazy-decoder cloud task has unresolved execution identity; this CPU decoder experiment neither retries that task nor reads its outputs. This device amendment is authorized because normal cloud admission is currently blocked. It must be recorded as CPU research, not Colab or T4 execution.

## Device and numerical implementation changes

The runtime uses the isolated task environment `affine_cpu_venv`: Python 3.14.4, PyTorch **2.14.1+cpu**, NumPy 2.3.5. The previously used cloud core version is PyTorch 2.14.1+cu130. The source explicitly rejects a torch version other than 2.14.1+cpu and constructs `torch.device("cpu")`. It does not monkeypatch CUDA discovery. The recorded CUDA-availability value is capability metadata; `cuda_execution=false` records the actual execution contract.

Relative to the pinned CUDA source, only the module description, protocol identifier, original-source provenance, CUDA environment initialization, device admission and construction, TF32 configuration, and device-result fields change. CUDA-only CUBLAS/TF32 settings are removed. PyTorch thread count remains one, OpenBLAS/MKL thread counts remain one, deterministic algorithms remain enabled, gradients remain disabled, and the unchanged base synchronization helper receives a CPU device. All forward arrays remain PyTorch float32; streaming moments, Cholesky solve, and diagnostic contractions remain NumPy float64. The CPU and CUDA arithmetic paths need not be bitwise identical. No cross-device equivalence, T4 timing, or throughput improvement is claimed.

## Immutable scientific choices

The twelve original frozen generators/refiners are seeds 11, 23, 37 × hepta/ordinary × latest/initial_only. Only four terminal 24→D affine heads, 5200 parameters in total, are fitted; every other tensor and all latent transitions remain frozen. The ridge coefficient is 0.001. The original residual-around-prior formulation, unpenalized intercept, transformed targets, unnormalized hidden features, 21-path uniform training objective, and streaming sufficient-statistic solve are unchanged. There is no hyperparameter grid, calibration run, smoke training, or new tuning policy.

Fresh data remain train4096/970101, select1024/970202, test1024/970303, and OOD1024/970404. Mini-batches remain 256 requests. All twelve fits finish before any fixed-path selection. Original and repaired heads independently select their strongest fixed path from all 21 candidates on select, with STOP-first tie order. Every selection is frozen before heldout data are generated. All negative findings, every candidate's utility and decoded semantic metrics, and both paired baselines remain retained. No previous critic, old sealed test, old gate, or heldout target is used for selection.

The complete original evidence contract remains: raw data/templates; each head's sufficient statistics, solve, float64 and deployed float32 parameters; all 21 paths' latent nodes, utilities, losses, decoded factors, modality correctness, joint correctness and agreement; unchanged-parameter hashes; hooks, costs, and full artifact manifests. Inference Linear MAC is unchanged by this last-layer repair; CPU fit contractions and pointwise semantic evaluation remain separately reported. Zero backward Linear MAC applies only to this closed-form subblock, not the complete neural training history.

## Admission, limits, and reporting

This is the first full formal CPU execution. Cooperative source elapsed bound remains 480 seconds. The runtime may impose a total 600-second process cap, a single CPU quota, and ordinary memory/niceness limits. A timeout or incomplete output is a preserved failed attempt, not permission to tune data sizes or hyperparameters. The source records its actual elapsed wall time, per-phase wall time, device, versions, hooks, and dense contractions. Runtime supervision separately records actual process CPU usage, configured CPU quota, elapsed wall time and memory/exit status. CPU process usage is not inferred from Linear MAC.

A dedicated independent NumPy audit must bind this CPU source/protocol and the unchanged inputs, retain all native-float32 versus float64 argmin differences/regrets, independently reproduce source-bound fits and fixed-path selection from raw evidence, and distinguish a numerical engineering envelope from a proof about every floating-point implementation. The original CUDA source, original protocol, and all earlier results stay immutable.
