# WSP 标准库：源码契约与 Hepta 接入边界

2026-12-20。本次审读四模块及 MIT 许可，复核已有两例有效输入结果；没有重跑实验或模型。**原语负责生成候选，Hepta 的实际行为、风险和机器计算负责接受。**

## 版本与证据

[标准库论文][paper] 是 2026-12-14 的 v1 预印本。本次另审较新代码快照 `ca2afba7a241038b22952af3921e6131fb4e285f`，不把它等同于论文实验版本；身份见 [manifest](primary_sources/wsp_toolkit/SOURCE_MANIFEST.json)。移植实质代码须保留 [MIT 版权及许可][license]。

[12 月 16 日的另一篇 v1 论文][tools] 覆盖 14 个开放权重模型，但各任务工具权限和 forward 预算不同；Go 使用 0/10/25/50 次评估预算，部分单回复任务另做 128K token 重试。其结果不能作为统一零 forward、相同成本的排名，也不证明 Hepta 收益改善。

## 四模块的契约

**线性补丁。** `nullspace_linear_patch` 按比例选背景协方差的最小特征值方向，并未要求特征值为零。低方差不等于严格零空间；硬保护须另证 `ΔW K_bgᵀ=0`。ridge 与可选秩截断允许编辑残差。误差、漂移在 F64 中计算后才输出 FP32，返回诊断不是最终存储补丁的验证。[源码][linear]

已有 [两例结果](primary_sources/wsp_toolkit/LINEAR_CONTRACT_QUALIFICATION_RESULT.json)：满秩背景 `I₂` 下，存储补丁背景平均漂移约 0.49751243、编辑相对误差约 0.70711553；真实背景零方向下漂移为 0，ridge 仍留下约 0.00497514 的残差。两例契约检查通过，checkpoint、模型 forward、训练及云调用均为 0，不是完整 benchmark 复现。

**秩一 steering。** `ΔW_up=u vᵀ` 以加权 ridge 求判别向量，用 `0.72 × mean(X_pos W_gateᵀ)` 的门代理和背景活动惩罚求输出方向。SiLU 保持符号不能证明此均值代理等于逐状态真实门；有限惩罚也不保证背景输出严格不变。代理投影的归一化不保证下游决策。[源码][rank]

**SwiGLU 编译。** `fit_zero_leak_gate` 显式计算平方 hinge 目标和梯度，经半光滑 Newton、Hessian 求解及 Armijo 搜索迭代；up 行使用 ridge。它没有完整网络反向传播，但使用局部目标梯度，不能称为完全无梯度。“zero-leak”的负尾饱和、软惩罚及有限样本诊断不构成严格零泄漏证明；输出还要转 FP32。[源码][swiglu]

**静态验证。** `inspect_delta_patch.ok` 仅表示有限数、没有已检查的形状错配且存在非零量；不提供基础权重时没有对应形状证明。秩按存储 dtype 计算，但两个 budget 字段独立于 `ok`，预算失败仍可 `ok=true`。运行时须显式规定预算合取/析取及行为接受规则。[源码][verify]

## Hepta 接入推论

接口应声明硬等式或软保护、可编辑原字、目标状态和固定表示。[Q147 的精确障碍][q147] 限于原固定特征、B49、动作比较及 margin；调 ridge 无法解除同一不相容合同，换表示后必须重建约束。

Continuation 应从 [风险一致的根节点目标](Risk_Consistent_Policy_Improvement_To_Weight_Constraints_ZH.md) 导出：固定风险阈值、净收益和环境，在全部候选可达状态验证优势，计入编辑及验证成本。First-Passage/Reset、Call/Put、Belief 所需状态缺失，不能用局部激活拟合替代。

hia 可让 Agent 定位、选原语、提议候选；最终机器验证须覆盖实际存储 dtype、运算次序、保护原字、合法动作、可达闭包和 NDU 收益风险门槛。失败即恢复原参数并核对原字及基线行为。这是接入设计，尚不声称标准库已修复实际 Hepta checkpoint。

[paper]: https://arxiv.org/html/2612.22773v1
[tools]: https://arxiv.org/html/2612.27474v1
[license]: https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/LICENSE
[linear]: https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/linear_patch.py
[rank]: https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/rank1_steer.py
[swiglu]: https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/swiglu_compiler.py
[verify]: https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/verify_ops.py
[q147]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/103bfc5b0f7f82383b1082645dd55125d22c3202/qualification/wsp_research_continuation_20261220_v70_6016/q147_multirow_ipm_exact_obstruction_actual/afteronly/REPORT_Q147_IPM_EXACT_OBSTRUCTION_ZH.md

