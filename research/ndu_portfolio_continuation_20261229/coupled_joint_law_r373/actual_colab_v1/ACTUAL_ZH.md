# 联合输出 law：真实 Colab 结果与独立保存核验

普通 HeptaRuntime Colab 请求 `ndu-r373-joint-coupling-282018-colab-v1` 已 COLLECTED。唯一 submit=1，cloud_execution_stopped=true，四项约定产物全部回收；正常 collect 确认 release=1。

冻结科学入口实际完成 **230/230 断言**：九对完整有限联合 law，38 次风险求解，21 次 bound sqrt enclosure，326 次二分迭代，0 bracket expansion。科学阶段原计时 wall 43,070,811 ns / CPU 42,986,288 ns；这不是训练性能或整个云调用耗时。无模型、训练或 native 前向。

独立保存核验源码在执行前已发布；唯一运行 **1050 项检查全部通过**。它从保存 p/Y/q 重建 moments、chi-square、root endpoint signs、概率界、原/robust 数值界和 STOP 选择，并连接真实 collect/release。没有导入科学候选，没有新增根、sqrt、模型或 provider 调用。

## 实际反例

以下是精确有理区间的近似显示；显示值未声明为向外舍入。严格完整端点保存在原 RESULT。

| 固定例 | 左侧 continue value | 右侧 continue value | STOP | 决策 |
|---|---:|---:|---:|---|
| C07：同成本/状态边际，不同相关关系 | 0.2692135997770468 | 0.3248265226417503 | 0.3 | 左 STOP，右继续 |
| C08：真实相关与错误独立近似 | 0.3248265226417503 | 0.2942945095326300 | 0.3 | 真实应继续，独立近似 STOP |

C08 在真实 law 下采用错误参考 STOP 的 regret 严格为正，约0.0248265226417503，在证明的2e上界约0.0883883476483184以内。reward、cost、discount、continuation、next-state/mode 都在联合原子中；成本并未事后独立取均值。

C02 保留了原 mean−sqrtvariance profile 非单调时与 simplex robust extension 的差异。原 profile 已有直接 Hilbert 空间误差界，但动态策略比较仍须共同完整单调域，或限于固定策略比较。不能将 robust 结果换名为原 NDU 在任意域的 Bellman 最优性。不连续 readout 例也验证：state 距离不能在缺失 readout Lipschitz 条件时直接当作 output-value 距离界。

## 实现含义与原件

实际 generator/critic 下一层需提供同一 context 下 action 条件化联合 law，并传递 STOP、预算、随机费用和完整 continuation。四个边际质量数值不足以决定该控制问题。Encoder 还须支持奖励与可行动作的充分状态，生成状态可恢复本身还不够。

本轮闭合了固定有限联合 law 的证明/数值接线及正常 Colab 回收。自然多模态模型质量、全动作 critic 校准及完整全仓审计仍在推进。

COLLECTED_MEMBERS.original.json 完整保留原24成员，其中 result/RESULT.json 的7101行原字未变。原 RESULT 209805 B / c1c4f6e1e2ffc5bd6f48450e4b731e94d0fd62b937f02bbab457411144076369；原 ZIP 151617 B / ba434cad833bd5637c364c564e2c4978db3543656db99d6fdddf66574070807b；24成员容器655162 B / d737977753a91bd1220c4c2905bea2bbd44a1d2640fc3fe8d63f35f814c5c535；独立核验44843 B / 6e1d0542e45d691588cfba4f24b6eac1d85dc01648d3131d8a83ba5877b3c29c。

内部 wrapper 的 aggregate_resources_proved=false、process_group_quiescence_proved=false 保持原值。外层正常 provider 停止与释放记录另行成立，二者没有混写。
