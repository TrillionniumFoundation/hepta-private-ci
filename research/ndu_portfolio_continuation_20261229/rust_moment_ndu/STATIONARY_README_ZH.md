# 有限状态一般 NDU 定常控制：原点解阶段

本阶段实现固定有限 MDP 的非 entropic NDU Bellman 点迭代和有限动作选择。**77个 Rust 测试通过，但独立科学资格失败**：576次 SciPy 固定策略根求解中48次未通过原预声明 success 状态门。因此本包完整保留 passed=false、外层失败回执及所有失败诊断，未把很小的残差改称通过。

## 方程与已证明的范围

模型使用真实有限转移 law、动作即时收益和标量非线性递归效用。对已通过不变域/单调门的固定模型，逐动作算子具有共同 C<1 的 sup 收缩率；有限动作最大化保持单调与该收缩率，故有唯一有限模型最优值。实现受累计工作数和截止时间约束，返回值、策略、观察残差及状态。

若在精确实数算子下观察残差为δ，值误差可界为δ/(1−C)；精确 greedy 策略可得2Cδ/(1−C)，有greedy误差ε时为2(Cδ+ε)/(1−C)。本点求解阶段没有完整 F64 舍入误差控制，所以相关输出必须保持条件性，numerical/all-roundoff error bound为None/null。后续独立 enclosure 阶段处理这一缺口，并不修改本阶段的历史结果。

STATIONARY_THEORY_ZH.md 和 STATIONARY_PROTOCOL_V1.md 记录精确定义、有限最优性与资格门。源 freeze 2684f294295ec2574da2d655924eb4154649701340c05ab36e46cacb4f7d2e5c。

## 真实失败与对照

主依据：[原最终回执](actual_stationary_v1/gates_v1/FINAL_GATE_RECEIPT.json)、
[原资格](actual_stationary_v1/gates_v1/qualification_v1/QUALIFICATION.json)、
[失败诊断](actual_stationary_v1/gates_v1/REFERENCE_FAILURE_DIAGNOSTIC.json)。

18个四状态二动作模型，逐模型16个固定策略、每策略两个初值，共576次独立 coupled SciPy root；保留确定性、稀疏和1e−9稀有事件 law。48个失败均为status 5，集中在模型12/13/14，分别19/13/16次；其最大方程残差4.16334e−17，仍不满足原成功状态条件。未调整阈值，也没有重跑原probe或测试来覆盖这些失败。

原观测最大值差约5.99749e−11、策略损失约1.35739e−13、Bellman差8.32667e−17。科学检查0.270646秒。小残差说明值得换用独立高精度参考排查，并不证明被拒绝的参考解已经合格。后续stage5只读重核这些原输出，有独立的源、算法、结果和SHA。

## 合并边界

本包在 range V2 后发布：新增 stationary 模块与lib导出，不覆盖已经加入 range 子模块的 moment_ndu.rs。原科学运行以先前标量依赖执行；后续独立 enclosure/stationary enclosure 已在组合源上运行各自门禁。manifest明确前置lib blob、冻结后lib blob和完整数据身份。

原 INPUTS.json、RUST_OUTPUT.tsv、QUALIFICATION.json 和失败诊断随小包保存；较大完整 POLICY_ROOTS 原件留在ROG，manifest记录精确字节/SHA与路径。二进制只保留身份。没有自然模型训练、生成质量提升或神经全局最优的声明。
