# 状态风险研究阶段与复现入口

本目录按冻结阶段保留方法、负结果和原始证据。2026-12-22 的续研包括：

| 阶段 | 已完成工作 | 实际证据与结论 |
|---|---|---|
| Stage 1 | 条件矩递推与当前状态风险比较 | 独立有理数枚举及 16,384 个 Q24 决策；3 个风险间隔不足案例继续保留 |
| V2 | shared nuisance 的联合目标后验 | 数学资格通过；98,304 个 S 事件未超过最强同信息基线，完整冻结为负候选；E=0 |
| V3 | 固定基线的完整剩余时域 Q 与 payload 精确积分 | 8 项资格测试通过；明确当前风险选错长期动作的 noisy-MAP 反例；E=0 |
| HIA native v1 | 八个 Q24 标量原语的直接机器码实现 | 262,148 次正常真实 native 调用及 10 次预期中止，逐项与原整数参考一致 |

V2 的 joint-risk、factorized-risk 和 factorized-risk Q24 在这批 S 输入上动作完全相同。联合信念修复没有在这批任务中产生新增收益。joint-risk 相对选定强基线的六家庭平均目标差为 +0.0000244524684，主要退化来自 noise-shift shared。选择数据不是确认数据；预留 E 未生成、未执行。

V3 证明的策略改进需要正确模型、完整状态和完整剩余时域。512 步序列中每步重新做两步 rollout 不满足该前提。未来 payload 的矩积分只用于固定、payload-blind 且不读取 counterfactual own state 的基线后续轨迹，不能直接替代改进策略的完整实轨迹评估。模型误差、数值误差和抽样误差分别记录。

## 原始二进制证据

Git 中的二进制证据以有界 JSON hex 部件保存，便于检查来源且避免把压缩字节交给文本检查器。未修改 NPZ、NPY 或实际共享库的原始字节；每个部件和完整文件都有 SHA-256，原阶段 manifest 的路径和哈希保持不变。在本目录执行：

```bash
python3 restore_artifacts.py --manifest v2/BINARY_TRANSPORT.json
python3 restore_artifacts.py --manifest hia_native_v1/BINARY_TRANSPORT.json
```

第一条恢复 26 个 V2 原始数组文件，共 1,809,965 字节；第二条恢复实际 native 库与原始资格数组，共 1,233,913 字节。恢复器在写入前校验完整内容，拒绝覆盖不同的现有文件，不执行任何恢复出的程序。发布前已实际恢复并逐一核对原冻结哈希。

## 方法入口

- `DERIVATION_ZH.md` 与 `belief_kernel.py`：Stage 1 数学及整数参考。
- `v2/V2_NEGATIVE_CANDIDATE_ZH.md`：全部 T/C/S 设计、负结果、计算成本和后验修复边界。
- `v2/development/`：完整观察、payload、事件、各策略动作、逐 seed 指标与工作账。
- `v3_rollout/ROLLOUT_DERIVATION_ZH.md`：有限时域策略改进、非 oracle 反例、payload 来源相关性与区间切换。
- `hia_native_v1/README_ZH.md`：固定 Hepta 后端、直接构建命令、原生调用结果及独立复建步骤。

源代码导入路径以本目录为 Python 根目录。独立数学测试可用 `python3 -m unittest v2.test_joint_observer v2.test_policy_boundary` 和 `python3 -m unittest v3_rollout.test_finite_rollout v3_rollout.test_payload_integration` 运行。历史资格 JSON 仍保留原执行结果，新的测试执行必须写入另一个工作目录。

`v2/development.py` 会写模型和开发结果。复跑应复制源文件及 protocol 到新目录，保留原冻结目录，不覆盖原始 T/C/S，也不能将同种子重跑记为新 E。HIA 编译与实际调用同样在新目录执行，保留实际源码、linker、ABI 与环境身份。
