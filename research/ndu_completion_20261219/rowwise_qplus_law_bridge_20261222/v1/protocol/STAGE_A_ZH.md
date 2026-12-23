# A：真实单行共享算子与定向路径

本组 SOURCE ONLY，未 import/编译/前向。父表达式来自固定 c0d848c6 的 selected_path.py/cost_trace.py/q_sampler.py；原文件不改。
forward_ledger 只观察实际 dense 调用，caller 明确给 witness14496 或完整row680992 上限；attempted/operation_returned/validated_returned 分开。
输入/输出 SHA 绑定具体调用返回字节，shape 保持单行，全部非 Linear 开销包含上层计时但不伪称 MAC。
row_ops.State 的 spent 只表示一条历史的已付注册费用，完全不读取 ledger 累计 audit 成本。
新定向执行和完整后验枚举都调用同一 draft_row/actor_row/advance_row；没有 model.tree、targets、labels、critic、旧缓存参数。
context90 + used_T/I + remaining + selected/max/gap 的顺序保留；STOP付actor288，payload逐字不变。
I 后 T 使用 initial token 的 image；T 后 I 使用实际更新 token 的 context。状态更新采用新 State，不原地改共享前缀张量。
模型必须 eval、所有requires_grad=False，实际调用在inference_mode；两元素c编辑由后续driver在no_grad完成。
30路径规格固定每seed两端×五路线、training input_index0、initial token0、T后token1。
到达节点只用本次返回概率编q+，由独立B组 reference_node核；该类别若无正count直接失败，不改见证。
没有PCG或其他RNG构造/抽样；这些是定向接线见证，不是自然分布样本。
attempt的最外计时/finally覆盖输入与observer安装前失败；restore_observed仅在实际检查后赋值。
observer在assignment之前登记install_attempted；即使安装部分失败，finally也恢复原binding，并保留失败。
失败保留实际dense attempt及原异常，不把未执行计数写成通过。B将补ReferenceNode(p,counts)独立合同。
本组三Python完成；B的exact_law尚未写出，当前仅AST身份检查不尝试import。每阶段交付不替代完整source闭包资格。
原workspace空间门4138e3/1在创建目录前拒绝，free249856B；新owned/tmp创建1e997e/0，约4.13GB可用。
ROG镜像属于source-only传输/审阅目录；未来科学目录普通exclusive-copy安装，不把工具控制sidecar当科学闭包成员。

