# 保存的 144 次前向：事后概率评分诊断

本事件只消费已成功的 `wsp0b80-pocket72-parent-child-cpu-v1` 原保存输出和原独立标签。原主要结果为 PRICE32 两臂均 1/32、ACT40 两臂均 20/40、72 行 top1 无父子变化。本次不修改主要指标、接纳门、原标签、分组或模型；不把本次结果称为未曝光确认、V3、运行时 gate、交易 PnL 或全局 NDU。

## 固定轴与评分

原 index 0…31 为 PRICE32，目标严格使用 LABELS.private.json 的 target_class；32…71 为 ACT40。ACT 目标固定为原 parent_correct 为真时 0，否则 1，不以本次父模型的预测重新标注。两个组始终分别报告，不重新平衡或选择子集。

对每个父/子保存 F32 logit 向量，提升到 Python binary64 后取 m=max(z)，w_i=exp(z_i−m)，S=fsum(w)。定义 p_i=w_i/S，NLL=(m−z_y)+log(S)，温度固定 1，不裁剪概率。PRICE Brier 为 sum_i(p_i−1[i=y])²（范围 0…2）；ACT binary Brier 为 (p_1−y)²（范围 0…1），不把它与二类向量 Brier 的二倍约定混淆。这是标准库/libm 的稳定数值诊断，不是精确有理数误差证明。

预先固定四个评分：PRICE32 NLL/Brier、ACT40 NLL/Brier。每项输出父均值、子均值、child−parent 配对差均值和每行配对差，负值表示分数改善；完整保留提高/相等/降低计数与差值范围，不事后挑指标。分别输出 logit 与同温度稳定 softmax 概率的逐行 L1/L2/L∞ 变化范数和组内平均、全组 L2、最大 L∞。

原 torch raw_price_probs 只在 PRICE32 另作逐行保存值诊断：父子改变范数、各臂与同 logit 稳定 softmax 的差异范数和原概率和偏离 1。它不参与 NLL 或 Brier，既不调用 torch，也不把 F32 raw 概率重新归一后混入评分。分数小差异的机器精度边界必须在报告保留。

## 输入、阶段与成本

先核本次原科学 RESULT 的完整字节、原事件成功回执和固定 LABELS 身份；从 RESULT 的 result.arms[arm].capture.records[i].artifacts 逐项绑定实际小工件。只读 208 个小文件（PRICE32×两臂×logits/probs，ACT40×两臂×logits），合计 4,224 字节；不得解开完整约 15 MB ZIP，不读激活、token、模型、权重或其他样本通道。全部小文件先读回并核 SHA，随后才执行固定评分。全部 72 行、144 次向量评分都必须完成；异常不重跑、不更改数据/算法或帽。

正式诊断进程白名单文件读取不超过 1 MiB，含源码、冻结协议、692,277B 原科学 RESULT、原 LABELS、原事件回执和全部小工件。冻结前仅做 metadata/source 准备，单独保留其操作记录；正式读取计量不冒充准备 I/O 或解释器/标准库装载的全系统 I/O。正式进程只用 stdlib：硬 CPU 2s、AS 128MiB、单 CPU、nice≥15、内部 alarm 4s、外部 GNU timeout KILL 5s；工件总量含 ONCE.lock 不超过 120KiB，终末 stdout/stderr 保留 8KiB，总额不超过 128KiB。

一次锁和独立输出目录保护事件身份。读取使用 NOFOLLOW、同 fd 的 regular/extent/stability 检查及全 SHA；audit hook 拒绝未列文件、延迟 import、网络和进程创建。每个输出文件及两级目录 fsync；stdout 计时是 fsync 后、stdout flush 前的快照，完整进程墙钟依赖原外层 timeout/执行回执。源准备、协议静审与实际诊断分开，当前尚未启动计算。

逐行输出属于私有诊断；Git 出版默认只保留源码、冻结合同、输入身份、完整执行回执及汇总，不公开原 logits/probs、标签或逐行 target。Library 已知配额满，本轮不再次尝试上传或删除既有文件。
