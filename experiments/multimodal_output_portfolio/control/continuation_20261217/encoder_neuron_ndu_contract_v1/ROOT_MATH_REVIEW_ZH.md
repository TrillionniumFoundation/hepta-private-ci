# ROOT：Encoder / Neuron / NDU typed 契约独立复核

固定研究源码基线 ca42f670e3e2501363d22f952df578a314290b14；发布前研究头 efab7d78b0fc70529f92b131be744ca5010f8801。
本次全文审阅 205 行 ENCODER_NEURON_NDU_TYPED_CONTRACT_ZH.md（6fc6891db01e8dae6748e5d09441720d7af826cc）；不将配套源范围账中的段落阅读改称全文阅读。
这是一份解析与接口审查；新的 Rust 数值适配层正在独立审阅，其编译、测试和真实 producer admission 均不由本文代替。

## 逐项结果

1. 以原 F32 位串表示的精确数为输入起点成立；有限性与原数域 ±8 必须在舍入前检查，不能先 clamp 后宣布输入合法。
2. 正常数 Q|x|=M·2^(E−126)，subnormal 为 fraction·2^-125；在本域最近偶数舍入只需整数移位与余数比较。负零归零仍须在输入身份中保留原 words。
3. ties-even 误差 ≤q/2，q=2^-24。原 stem 的向零整除误差严格 <q；两个不同舍入算子没有被混同。
4. 使用完全相同的冻结 Q24 权重，逐行误差严格小于 q+(q/2)Σ|A_ji|；若换用另一套浮点权重，另加权重与 bias 误差。
5. n=768 且每个权重绝对值≤8 时，3073q 是保守解析界，既非已测误差，也非整个 encoder 的误差。
6. 原 n≤4096 的合法域给 accumulator <2^67，容于 i128；仍保留源码 checked 算术和输出域拒绝，不修改 cap。
7. 后接真实 affine head 可再传播 q+Σ|c_ji|e_i。只有在共同有效域且距 ±8、uncertainty 和 abstain 边界有足够裕量时，才同时保障执行分支不变。
8. 若真实动作分数误差为 β_a，计算 winner 与各竞争者的间隔超过 β_a+β_b 则保序；一般 regret≤β_winner+β_opt。这里真实分数不能未经证明替换成任意 logits。
9. 对全相关 continuation 的消费者算子一致 Lipschitz 条件，可把上述算术误差接入已归档 Bellman 误差递推；有限样本拟合、ECE/OOD 或字段摘要本身不提供该一致条件。
10. ±2^-26 的 F32 输入均量化为零，符号判别奖励仍可相反；此反例在合法数值域内，说明数值逼近与决策充分性是两个独立条件。
11. 原 stem 使用 missing=1 / present=0；missing 块为零且不加 bias，全部缺失仍拒绝。真实失败或未定态不能任意转成“合法缺失”。
12. 四个 768→4 投影加四个 missing 位构成20维新 profile；研究 typed16/F32/tanh 与之不同。12304 个 i64 参数是尺寸计数，不是成本/RSS证据。
13. 当前时钟、剩余预算、completion reserve、decoder 阶段、动作菜单与目标需要消费者实际读取；摘要承诺值与把值送入数值头有不同作用。
14. 时间变换 t'=ct 与 Brownian 旋转 W'=√c O W(t'/c) 下，Z'=OZ/√c；driver、drift、diffusion 按文中同时变换，保留原问题。只改 timestamp 或 encoder 坐标不足。
15. 一次物理调用终态与整个控制 episode 终值不同；文中两步反例的正确最优先选 continuation=1 的动作，错误置零会选当前0.5，推导成立。
16. η=ln2、净回报±1 的动作其分区函数为5/4，CE=−log2(5/4)<−1/4；把随机成本在 CE 外减均值会反转与恒定−1/4动作的排序。成本必须保持同一路径配对。
17. existing owner 的 admission/readback/private prepare/commit 已存在；真实四模态 producer 的认证、各次成本及持久 readback 接线仍须具体实现。本次纯数值层不发放权限。
18. HIA 可承载具有同一整数语义与输入契约的叶算子；这不推出原生 F32/tensor/AD/GPU 支持，也不替代一般 g_y/g_z 的 NDU 解算器。

## 后续可验证产物

- 先审核并提交原 F32 words → 有限域 Q24 → 现有 MultimodalStem 的非授权数值层，绑定完整 profile/projector/原 words 与模态槽位。
- 用实际整数边界、负数 halfway、缺失极性、相同量化值但不同原 words 的身份差异来检验实现；不编造已执行测试。
- 新20维头、真实 producer owner、完整失败成本、动态状态输入和自然64-forward bank 分别验收；不从本解析契约推定这些工作已经完成。
- 既有负向自然实验、失败作业及未知历史继续保留。本文不主张全策略全局最优、BP 已被替代或全仓所有阻塞已关闭。
