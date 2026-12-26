# Calibration 02 独立只读审计

**完整审计通过。** 原始选择资格、排序、九候选记录、18 项 D/N 交叉界、阶段来源与已知预算均独立重算一致；九个安装后 NPZ 也全部由独立远端文件 SHA 回读绑定。没有运行模型、加载 NPZ 数组、执行新 CE oracle、读取最终 test 或修改选择规则。

## 选择及质量范围

仍选中 **N_rho1e-06_beta16**。九候选中六个符合冻结的原资格规则；合格排序依次为 rho=1e-6/1e-3/0.1、beta=16 的三项，再到同 rho 顺序的 beta=256 三项。排序使用原规则：适配 NLL、安装后增量 Frobenius 范数、-rho、-beta。

| 选中候选的校准观测 | 数值 |
|---|---:|
| parent 适配 NLL | 4.367020860788211 |
| N 适配 NLL | 4.364513254646809 |
| 保护 NLL 增量 | -0.0009472934592515969 |
| 保护 KL(parent‖N) | 0.000013955429903756897 |
| 保护 top-1 变化数 | 0 / 128 |

三个 beta=1 候选虽然适配 NLL 更低，但保护 top-1 变化数分别为 2（rho=0.1）、10（rho=1e-6）、9（rho=1e-3），均超过冻结上限 1，因此保留为不合格项。没有依结果改变门槛。

全部九个候选完成实际 FP32 输出头安装、校准读出、一次预留原 CE 诊断及父参数恢复。原理想训练收敛状态及全部旧记录保持不变。安装后梯度按原协议作为诊断，不新增 1e-7 的安装后梯度门；选中候选的安装后 B 梯度 Frobenius 范数为 0.0023601669130065934，不能把“确认记录成功”改称该安装点满足理想训练的梯度停止精度。

9 组参数各有 ideal/installed 两个交叉界，独立重算 **18/18 通过**，且所有记录、方向及容差与冻结来源一致。这是已保存浮点标量的交叉一致性检查，仍不是区间数值证书。最终 held-out 质量、D/N 同质量比较、生成结果和端到端加速不由本次校准审计建立。

## 来源、实际产物和失败保全

新 selection 是 f1d44942b532c4936800dd566568010751e2e55690913e4f12fc7378a7373965，实际 wrapper receipt 是 4de208770a614a0f85706b2333517cedc37411773c4d8351f3e7222b276f55b2。回执的完整 plan 对象与已授权恢复计划 0b0d2f3d5ddda5ed7f3dbe19b3a2f0482e618a002f6322775aad06124f5aa0a5 完全相等；执行前后来源及输入 hash 未变，exit=0。

远端九个安装产物共 **10,682,716 字节**。逐项核对 operator manifest 与其绑定的原生文件信息回执，包括实际完整 SHA、路径、长度及版本，再与 selection 的预期 SHA 比较，全部匹配。不是仅将预期 SHA 转抄为验证结果。此前五次原生元数据连接错误完整保留，后续成功回读闭合了缺项。

第一次数值审计的产物覆盖字段为 false，反映当时尚未完成的远端哈希覆盖；该真实回执保留不改。补齐独立原生证据后，以只读适配清单再次运行同一审计器，生成新的完整审计回执，覆盖字段为 true。没有改变审计器或任何科学源。

## 成本范围

已知 training + 独立训练审计 + 本次 calibration_02 的候选 mixed calls 合计 **226**，单候选最大 **36**；本次九个 installed CE postcheck 都恰好调用一次。实际 head readout 为 5760 / 5760 行，loader qualification 探针单列 32 token；共享 parent 目标/梯度检查 2 次单列。这里的 226 是不同类别工作的计数，不是等成本 CE 计时。

原 B 仍不收敛且回退 parent；原 D 选择保持 D_rho1e-06_beta16；原 B 失败搜索 701.2246339134872 秒全部保留。首个已隔离校准任务的历史执行与成本仍未知，来源记录 6b471812e557b6e00bd7014fe50d67deaa0cd1ec30dea8363cb57fca93015acf 单独绑定；226 不声称覆盖该未知历史，也不把未知项设为零。完整成本加总由独立成本 ledger 维护，本报告不再重复加总其窗口。

## 审计文件及固定 pin

以下文件均位于 /workspace/scratch/66c09050769a/pft-newton-calibration-audit/。

| 文件 | SHA256 |
|---|---|
| audit_calibration_selection.py | 0b9870ab27466790673ec39871c8c109f4fa8465d332a20344122afc2bdc8a7d |
| CALIBRATION_02_SELECTION_AUDIT.json（首次数值审计） | 55c6bb6d38e4473dfabeda5ddf41daa4b2dd77075c5d6cf4c0cbbfb32c929c30 |
| CALIBRATION_02_ARTIFACT_PROVENANCE_AUDIT.json（9/9 原生 hash 证据） | 00df4be47b656b280d93c021d67ef08aaf089b3f5a14d2a9788d5420347c9e18 |
| CALIBRATION_02_COMPLETE_AUDIT.json（完整审计） | a949854ca4003f2c4951bfcc890d0d8436d93631090b85eac4c5d0565e8b36bb |

Operator 原始 manifest 为 /workspace/scratch/66c09050769a/pft-confirmation-recovery02/INSTALLED_NPZ_REMOTE_HASH_MANIFEST.json，SHA256 88f3cc6561c55ca139be7bda458ba73f3a1e805b5072104437241b1a819eda0d；实际 selection、STARTED 和九份原 JSON 在同目录 actual_readback/calibration_02/，wrapper 原件在 actual_readback/execution_02/。完整审计回执绑定所有输入、原始来源、artifact 验证清单与审计器 SHA。
