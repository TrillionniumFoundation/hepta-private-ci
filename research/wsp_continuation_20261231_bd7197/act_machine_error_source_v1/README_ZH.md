# ACT 实际误差桥：源与证明交付

本包给出参数化误差组合和可核充分条件，不升级任何原 actual=null。主文 ACT_MACHINE_ERROR_BRIDGE_ZH.md 完整区分理想固定 pooled 变化界、原实际 Pocket 后端、新参考后端和下一可研究参数接口。

关键新结论：利用有限 F32 两 logits 的格距，在原 T∈[1,10^6] 且非 OOD 分支中，F64 独立除法的归一化 gap 误差受 11×2^-27 控制；不需要用巨大共同 logit 偏置作粗界。在实际 softmax2 另有 2^-20 绝对误差证书时，阈值折算误差小于 7.2。若每行 baseline+uniform-candidate ACT 误差≤1600，且原精确余量≥1608.4175，就有严格排除条件。所有证书目前仍待真实 Pocket 身份与域绑定。

官方 v2.9.1 候选源码说明默认 GELU 可以走 oneDNN，而 AVX float erf 走多项式+exp；F32 字段不自动意味着标准 F32 GEMM。因此不能把 ROG torch 2.9.1+cpu、有限 sample 或名字“erf”代替实际 kernel 资格。

source/conditional_error_budget.py 只提供精确有理数的条件记账函数，输出 actual_ACT_excluded 始终 null。未调用任何函数、未读新数组、未做数值测试，不是已经可实际授信的 owner。

SOURCE_PINS.json 记录已读原来源与官方 blob，BACKEND_REQUIREMENTS.json 列明确证书域和未绑定字段。没有 backend 开关修改、候选权重更改、H 作业、Git ref 修改或交易动作。
