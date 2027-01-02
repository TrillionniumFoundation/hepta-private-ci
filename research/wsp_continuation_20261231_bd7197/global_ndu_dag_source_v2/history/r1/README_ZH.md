# 有限 DAG：动作可达性与完整 NDU 价值

本补充以固定主干 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1 的 marked-event 联合费用与 implicit-NDU-v3 六份 primary 源为基础，给出能够直接落到 planner 输入合同的有限图充分条件。它是数学与接口源稿，没有新的模型、数组、求根、梯度、求解器、采样、H 或 SDK 调用。

主要结论在 THEOREM_ZH.md：完整状态对与联合 mark 耦合可证明完整 payoff law 同一；有误差时用 E_z² <= sum pi(b+E_child)² 反向传播，再用 kappa=sqrt(1+beta²Delta) 转为全局价值界。费用、reset、终值和信息时钟都须纳入。单独的 ACT 动作保持或 72 个捕获上下文一致不足以满足这些条件。

指定递归 NDU 的单调域、盒保持和 action margin 与完整轨迹 J 分开；共享参数族的可实现性 gap 保留，不能把自由节点最优值当实际神经族可实现值。INTERFACE_SPEC_ZH.md 给出三张图的 crosswalk、明确的 UNKNOWN/有限支持状态和参数块优先级。

SOURCE_BINDINGS.json 固定原来源路径、Git blob、字节数与 SHA256。Git 交付只保留新源稿与这些明确指针，六份上游原文没有在当前研究目录重复铺开；完整 Library 包额外保存它们的原字文本供离线复核。它们不是本包新执行源码，也不是新的实际结果。

CLAIMS.json 的 actual/production 资格均为 false；本文没有为真实负 Brier、receipt digest 或 Pocket 完整收益填入任何 epsilon/eta。有限反例是手工数学构造，没有声称当前 checkpoint 产生那些 law。

来源映射：S1 marked-event 理论，S2 对应 model.py，S3 implicit 算子，S4 原一阶误差证明，S5 V3 资格说明，S6 主干原始目标说明。既有数值结果只作为原来源状态，不在本文重算或重新签定。
