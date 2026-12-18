# 续作入口与当前门

当前没有启动 Newton 自然数据补充，也没有安排后台续作。原正式 fit 的完整 seal 与 ROG 回执仍待权威读取；只能沿原作业身份恢复，不得因连接不明重投。下面是恢复后可以直接复用的命令参数，不是已发生的执行记录。

## 已固定的身份

| 对象 | SHA256 |
|---|---|
| 原 v5 SOURCE_FREEZE.json | ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91 |
| 原 INPUT_MANIFEST.json | 793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74 |
| 本轮实际 TRAINING_OBSERVATIONS.npz | ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4 |
| 本轮实际 CALIBRATION_OBSERVATIONS.npz（本补充不读取） | 4fcb56b23ea5ba5f3e489ec245e013d8f7327f64338b92412e6567e18debd5b1 |
| 新 NEWTON_SOURCE_FREEZE.json | 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba |
| 新 core | 963d02e398b44c7e8eb1a615950fbbd3b6997b26ed122044c6cc739141eb8265 |
| 新 training-only runner | b2e2c38b406ce6b7294303a4c4a4ff15c4bd8e93efcf9f7c2e686e20c208d88e |

本机打包目录：/tmp/pft_newton_reference_66c09050769a/。
ROG 使用已经实际建立的 /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-canonical-env-v1/deps；解释器 /home/qian-qi/.venvs/rocm10/bin/python。不得另装版本或把包环境不符解释为数学失败。

执行时 PFT_V5_SRC、PFT_V5_FREEZE 应取原权威任务的实际七源目录与 freeze 文件；PFT_NEWTON_DIR 是新包在 ROG 的独立目录。这些地址须实际核对，不能用尚未证明存在的路径代替。新 out 目录必须不存在。每一步使用新明确的 durable idempotency key，执行状态不明时只读回同一 key/job，不另投。

## 1. 恢复原封存，再做独立选择审计

必须先拿到原 SELECTION_FROZEN.json 的实际 SHA，核 18 项完整、旧失败保留，并运行原 audit_sealed_selection.py（Git blob0b71c0f2ae63ec52345407bb8817836bf71fda88，源SHA2560fd6203c2b3004575abb0609664f66de66590767c83106c8aae8d4b15cfbe5d8）：

python audit_sealed_selection.py --selection <原seal绝对路径> --selection-sha256 <实际sealSHA> --source-freeze <原freeze路径> --out <新审计文件>

原 audit_training_stops.py（blob9d5ebbae0bb2e8461481ca021185f01a89fdddde，SHA2569f0ead5660829f6cbe6b9be25af1fe32d9a102c8abde7463a26e2c817e70f40b）可随后串行运行，加入 --worker-source <七源目录>。它重算九B的梯度并保存实际安装 lbfgs.py 字节。这个读原selection的诊断会接触旧校准元数据；其 calibration_loaded=False 只应解释为未读校准tensor/cache、未执行校准评估，不能写成完全没读旧元数据。具体 LBFGS 内部早停分支在原 v5 未记录，除非新增独立证据，不得凭残差猜定。

## 2. 目标环境 16 项资格

要求 source freeze 和所有包 pin 一致。core/tests 本地14项已过；另外两项用原冻结 Torch CE 检查目标、梯度、HVP 和接受门。命令示例（变量由权威路径填入）：

```sh
env OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
  PYTHONPATH=/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-canonical-env-v1/deps \
  /home/qian-qi/.venvs/rocm10/bin/python \
  "$PFT_NEWTON_DIR/qualify_newton_against_v5.py" \
  --worker-source "$PFT_V5_SRC" \
  --original-source-freeze "$PFT_V5_FREEZE" \
  --supplement-manifest "$PFT_NEWTON_DIR/NEWTON_SOURCE_FREEZE.json" \
  --supplement-manifest-sha256 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba \
  --out "$PFT_NEWTON_DIR/qualification_v2_01"
```

读取实际 QUALIFICATION.json，必须是16项、0 failures/errors/skips、successful=true，前后文件 SHA 与新 freeze 相同。原版本12项与本地14项都不能代替这一步。资格不加载自然训练缓存、模型、校准或最终测试。其耗时另记。

## 3. 仅训练缓存的九项补充

仅在原选择审计和上一步资格实际通过后执行。PFT_SELECTION_SHA 和 PFT_AUDIT_SHA 必须来自原件读回，当前没有这些实际值，不能虚构或自动填猜测值。

```sh
env OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
  PYTHONPATH=/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-canonical-env-v1/deps \
  /home/qian-qi/.venvs/rocm10/bin/python \
  "$PFT_NEWTON_DIR/natural_newton_training.py" \
  --selection "$PFT_SELECTION" --selection-sha256 "$PFT_SELECTION_SHA" \
  --original-selection-audit "$PFT_AUDIT" \
  --original-selection-audit-sha256 "$PFT_AUDIT_SHA" \
  --original-source-freeze "$PFT_V5_FREEZE" --worker-source "$PFT_V5_SRC" \
  --supplement-manifest "$PFT_NEWTON_DIR/NEWTON_SOURCE_FREEZE.json" \
  --supplement-manifest-sha256 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba \
  --out "$PFT_NEWTON_DIR/training_v2_01"
```

程序只读取已经固定的 TRAINING_OBSERVATIONS.npz，并逐项从零运行原九组；不加载模型，不读取校准tensor或最终测试，不改变原选择。完成时必须读取实际 NEWTON_TRAINING_FROZEN.json 和全部九项报告，保留不收敛/异常项及所有成本。

训练侧新结果不能直接成为“强基线效率提升”结论。后续物理 FP32 安装、同规则校准和新封存后的泛化评测需要另一个明确冻结入口；目前未实施那些阶段。本次 mixed-oracle count 只是工作分类，不等价于相同成本的 CE 目标评估次数。

## 独立审阅与失败历史

independent_review/ 内是 inverse_theory 的原字节副本与 REVIEW_MANIFEST.json：v1 数学审阅、两个初始失败原件、v2 增量审阅、独立2/2重放及其源。它们已经逐项 SHA 验证，未修改内容。v2 core 的数学前缀除注释外与v1逐字相同，常规 Newton/PCG/Armijo/终验代码去掉新增 phase 记录后逐字相同；V1_TO_V2.diff 保存完整增量。

Git API 限额期间这些新内容只保存在本地与会话存储，expected Git object ID 不是远端已经接收的证明。继续上传应等 API 可用后由 root 统一处理，所有 branch/ref 写入仍归 root。
