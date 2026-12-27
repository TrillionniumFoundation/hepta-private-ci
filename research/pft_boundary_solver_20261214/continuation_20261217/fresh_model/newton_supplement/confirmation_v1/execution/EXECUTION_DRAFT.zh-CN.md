# 三阶段执行草案

**尚未部署或执行任何真实校准/测试。所有 ready_for_authorized_execution=false，wrapper 会拒绝执行。**

顺序固定：冻结和逐字部署新包 → 九项 Newton 实际安装/校准并封存新选择 → 原 v5 parent/D/B/C 四臂 final → 新 parent/N 两臂 final。原四臂外围 pin 先验证新 calibration seal，再允许原 evaluator 读取 test。

所有阶段采用原 ROCm Python、canonical-env-v1/deps、OMP/MKL/OPENBLAS=4、CPUQuota400%、MemoryMax6GiB。7200秒只是supervisor上限。唯一key、新输出和receipt目录；重连只续读原身份。

外围wrapper单独记录计划SHA、输入前后SHA、child wall/CPU/RSS、pre/post核验wall、日志字节与SHA、最终文件SHA及失败状态。child wall包括启动/import/科学工作/序列化。单一阶段耗时不代表端到端优势。强杀后缺最终receipt保留为incomplete，不能换key自动重跑。

原config文件由冻结 natural_runtime.load_model 的精确pin验证。新两臂需要 original-final-results/-sha256 与 original-per-example/-sha256 四项同时提供；可选 D_N_PAIRED_NLL.npz 不是必须输出门。

wrapper SHA256: efaf7b8574aeeb0d841cf3048410fcec6a9e70cffda34c955278ded6ef6e6f38

## 待绑定

root已审查并发布的confirmation manifestSHA、实际新cal sealSHA、原FINAL_RESULTS及PER_EXAMPLE_RESULTS的实际SHA、每个ready计划SHA与执行授权。新的remote根目录需确认create-only。输入来源均是此前实际qualification/training/audit原件。

## 精确 argv

### 01_newton_calibration

```json
[
  "/home/qian-qi/.venvs/rocm10/bin/python",
  "-B",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/confirm_newton_calibration.py",
  "--original-selection",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/SELECTION_FROZEN.json",
  "--original-selection-sha256",
  "b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8",
  "--original-audit",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-sealed-audit-b903770e-v1/SELECTION_INDEPENDENT_AUDIT.json",
  "--original-audit-sha256",
  "c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007",
  "--original-source-freeze",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5/SOURCE_FREEZE.json",
  "--worker-source",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5",
  "--confirmation-manifest",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/NEWTON_CONFIRMATION_SOURCE_FREEZE.json",
  "--confirmation-manifest-sha256",
  "UNRESOLVED_CONFIRMATION_MANIFEST_SHA256",
  "--model",
  "/home/qian-qi/HeptaRuntimeTasks/pft-native-transfer-20261214-065e51657624/offline_v2/model.safetensors",
  "--config",
  "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json",
  "--inputs",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs",
  "--newton-source",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218",
  "--newton-source-freeze",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/NEWTON_SOURCE_FREEZE.json",
  "--newton-qualification",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/qualification_v2_01/QUALIFICATION.json",
  "--newton-qualification-sha256",
  "2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21",
  "--newton-training",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/training_v2_01/NEWTON_TRAINING_FROZEN.json",
  "--newton-training-sha256",
  "72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774",
  "--newton-training-audit",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/training_v2_audit_01/NEWTON_TRAINING_INDEPENDENT_AUDIT.json",
  "--newton-training-audit-sha256",
  "d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3",
  "--out",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/calibration_01"
]
```

### 02_original_four_arm_final

```json
[
  "/home/qian-qi/.venvs/rocm10/bin/python",
  "-B",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5/natural_evaluate.py",
  "--model",
  "/home/qian-qi/HeptaRuntimeTasks/pft-native-transfer-20261214-065e51657624/offline_v2/model.safetensors",
  "--config",
  "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json",
  "--inputs",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs",
  "--input-manifest-sha256",
  "793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74",
  "--source-manifest",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5/SOURCE_FREEZE.json",
  "--selection",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/SELECTION_FROZEN.json",
  "--selection-sha256",
  "b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8",
  "--out",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/original_final_01"
]
```

### 03_newton_two_arm_final

```json
[
  "/home/qian-qi/.venvs/rocm10/bin/python",
  "-B",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/evaluate_newton_confirmation.py",
  "--original-selection",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/SELECTION_FROZEN.json",
  "--original-selection-sha256",
  "b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8",
  "--original-audit",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-sealed-audit-b903770e-v1/SELECTION_INDEPENDENT_AUDIT.json",
  "--original-audit-sha256",
  "c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007",
  "--original-source-freeze",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5/SOURCE_FREEZE.json",
  "--worker-source",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5",
  "--confirmation-manifest",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/NEWTON_CONFIRMATION_SOURCE_FREEZE.json",
  "--confirmation-manifest-sha256",
  "UNRESOLVED_CONFIRMATION_MANIFEST_SHA256",
  "--model",
  "/home/qian-qi/HeptaRuntimeTasks/pft-native-transfer-20261214-065e51657624/offline_v2/model.safetensors",
  "--config",
  "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json",
  "--inputs",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs",
  "--newton-source",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218",
  "--newton-source-freeze",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/NEWTON_SOURCE_FREEZE.json",
  "--newton-qualification",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/qualification_v2_01/QUALIFICATION.json",
  "--newton-qualification-sha256",
  "2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21",
  "--newton-training",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/training_v2_01/NEWTON_TRAINING_FROZEN.json",
  "--newton-training-sha256",
  "72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774",
  "--newton-training-audit",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218/training_v2_audit_01/NEWTON_TRAINING_INDEPENDENT_AUDIT.json",
  "--newton-training-audit-sha256",
  "d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3",
  "--newton-selection",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/calibration_01/NEWTON_SELECTION_FROZEN.json",
  "--newton-selection-sha256",
  "UNRESOLVED_NEWTON_CALIBRATION_SELECTION_SHA256",
  "--original-final-results",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/original_final_01/FINAL_RESULTS.json",
  "--original-final-results-sha256",
  "UNRESOLVED_ORIGINAL_FINAL_RESULTS_SHA256",
  "--original-per-example",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/original_final_01/PER_EXAMPLE_RESULTS.npz",
  "--original-per-example-sha256",
  "UNRESOLVED_ORIGINAL_PER_EXAMPLE_SHA256",
  "--out",
  "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-confirmation-20261218-v1/newton_final_01"
]
```
