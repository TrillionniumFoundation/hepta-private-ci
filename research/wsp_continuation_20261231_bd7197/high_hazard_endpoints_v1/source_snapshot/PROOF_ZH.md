# 两个最大合法 F32 端点：一次验证的数学和执行边界

## 固定选择，不从开发标签选参数

本协议仅接收已完成的训练保护射线结果 fe5070f1cb23077faf49285458a99192ce73226eb62356e2c535e52235943bdb。其两份 original_a_pass 均为 true；独立实读审查为 a431483edfcd4c3c66f9c890d2a46bc99285d0d27895aa2df07c85ac8f67b129。HCSN 只取 half-word 0x3c0338af，EWMA 只取 0x3c2e248a。两者分别是已证明合法集合中的最大 F32 half-word。这里不重新求区间，不测试中间参数，不解码开发面板后选择端点。

设正 half-word 表示精确 F32 数 h，原有效系数 a=2h。只改 row0,col46=-h；row0,col47=+h；row1,col46=+h；row1,col47=-h。每个 96-word 原 joint candidate 只改变索引 46,47,94,95 四字，其余 92 字包括符号零必须原字不变。旧 parent 仍是原 RMS 加权 L1 预算的锚，不能以旧 joint candidate 重新设预算零点。

构造后的有效系数精确等于结果中的 last.effective_a_exact，且不大于实数区间上界。因为原 parent 的 q 列全部是正零，原射线的预算等式为 C_fixed+(rms46+rms47)*a；本次同时以实际两个 F32 行重新精确算原 parent 差分范数并核对该等式及预算 4。两候选先写不可覆盖的 384 B 文件及选择收据并 fsync，再解码开发行。

## 原训练 guard

完整复用原 posterior_guard.py，SHA 4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f。每个表示使用原 384 训练特征/原 q 中按原顺序选出的 354 保护行、原 signs、原未放大 mu 和原完整 RMS，调用 certify 一次。24220104 与 24220105 的原错误方向保护行不删。所用原 parent 的跨三个归档身份一致，q 部分正零、数值中心化均实核。

guard 对精确二进制数使用有理算术，误差模型仍为 gamma99=99/(2^53-99) 和 Tiny=196/2^1074，原浮点读出包络、原预算以及原 margin 条件均不变。若此处拒绝，本次执行失败并禁止进入已暴露面板；不能改 margin、加容差或另选端点。

## 新候选数值资格不能继承旧权重结论

原 v5 的原 verify 1536 行已完成，精确 q 最大误差及完整归档已被独审；其严格输入拒读 gate 和外层 exit1 永远保留为 FAILED。原 360 秒方案也仍为 CLOSED_FAILED。本协议只复用其数值证据，不复用其执行资格，也不把旧候选 ideal-q 稳定性授予新权重。

设保存 q_i 与该固定十二假设模型的精确参考 q*_i 满足每个坐标误差不超过 epsilon。epsilon 是原报告 maximum_q_error_upper 的精确 binary64 值；先与报告中 7747/7795-bit 精确比值比较，确认它向上包住精确全局最大值且不超过原 1e-12 阈值。随后使用这个较短的 dyadic epsilon，避免在每行重复大分母运算。这一步没有重新计算任何参考后验。

新 F32 两行权重差记为 v_j。对任一保存行 h=(old24,q)，精确保存分数 S=sum h_j*v_j；精确参考只替换最后 24 个 q 坐标。因此
|S* - S| <= epsilon * sum_{j=24}^{47}|v_j| = B.
这对两候选分别从实际目标字节计算。原二元规则是 observed_score>0 时 +1，否则 -1，含正/负零均判 -1。新数值充分条件分别为 S-B>0 或 S+B<=0；否则记录 ambiguous，并拒绝该候选的数值采用资格，不声称已证明发生错误。

实际 F64 分数由原 C.score 函数在实际 native target 的 readonly NumPy view 上计算。已资格 dyadic_readout.py (a1bbb53311da250d1554293d4d3f6fea7bba21460a0d0923441551b994559720) 与原 Fraction readout 在有限 48 设计/2x48 F32 域精确等价：共同二幂分母求精确 S 与原 gamma99*sum |h|*(|w0|+|w1|)+Tiny。每行核 observed 与精确 S 的包络。该核不改变真实 score、权重、旧数值门或浮点输入。

这个迁移界可能比原每坐标误差加权界保守。歧义是数值资格缺口，不是对真实错误的证明；本次不自动追加参考调用消歧。所有结论仅适用于原保存 1536 行与原声明 q 模型，不证明该有限假设支持包含真实环境参数，不证明真实金融概率准确或端到端新状态生成包络。

## 十二项质量门

逐字提取原 gate_pass；对每表示、每六家族，计算新候选对原 parent 保存预测的 repairs 和 regressions。两个静态家族要求净差 >=13，其余四族要求 >=-5，每族分母 256。原 +5pp/-2pp 浮点门同整数判定的等价校验仍执行。每个新候选只执行 1536 次实际目标头读出，共 3072 次。

原 parent、旧 joint candidate、mixed-sign control、所有原基线和终态消融分数按原字保存数据列示；它们本轮不重新 forward。最强可用无特权基线从预定十个原 baseline 取最大正确数；known_process_bayes 单列为特权过程参数诊断。新候选的五终态消融本轮未执行，不能把旧候选消融当成新候选结果。此次不 bootstrap、不产生 RNG、不生成样本。这里只复用原准确率门，未运行 NDU、未声称交易收益或人群泛化。

## 实际目标和回滚

保留原 shadow_native.py 字节。新的 FieldOnly 构造只加载原 field96_stage_restore_v8.so (19240 B, SHA 1cc734a850c3158747474e78d324dab0c30b560183fce7e339951fbaafccc24d)，不加载 NDU DLL。field_call、Guarded、IsolatedOwner 和 generation 语义不改。每表示两个 native 调用：parent->candidate 的 stage，再 candidate->parent 的 restore。两个 private target 均以原 parent 字节初始化，使用同一地址读出，输入/目标 canary 与别名隔离不变。这里是离线串行隔离对象，未安装 self-host 执行器、没有线上模型租约、不是硬件 CAS、不是持久事务或 crash-safe rollback。

每个表示在 stage 前及 restore 后对同一个训练保护设计调用原 score 各一次，确认实际 F64 输出位级相等，总 4 次探针。成功完成必须总 4 个 native field 调用、两目标原字恢复（包括符号零）、canary 和本地输出恢复。即使任何质量门失败或数值迁移歧义，正常完成仍无条件 restore。未确认 native 调用、进程被杀或原生崩溃不能凭 generation=0 宣称未改变/已恢复；此时新执行失败、完整进程隔离状态单列，生产采用仍为零。

## 工作量和费用

成功路径：两份新候选，各 384 B/四个真变字；原 guard 2 次，708 行/1416 行 dot 等价；原 C.score 标量函数 3076 次（3072 新候选 +4 探针），6152 行 dot 等价；总新 head 读出等价 3784、总 row-dot 等价 7568。dyadic 数值包络 3072 次；新 posterior reference、Core 状态、生成器、训练、optimizer、bootstrap、显式科学 RNG、NDU native、额外参数试验及生产采用均为零。runtime imports 内部 RNG 未插桩，不能由显式计数为零推断整个运行时绝无随机内部活动。

成功已返回的 guard 才能根据原源码确定其 354 个 score 读出；guard scheduled 行数只是调用前排定上界，不当作失败前实际完成数。NPZ/JSONL 的批量解码若中断，持久计数是完整批次下界，不代表未触及任何前缀。native 和 score 的显式尝试/返回各自计账。停止新工作 30s，worker 总 40s/CPU35s/512MiB；owner 总成功45s、绝对清理47s、CPU3s/128MiB；外部唯一 H 请求47s/100%/768MiB。所有时间从入口计，包含 Python 启动由外部 H 合同覆盖、输入检查和末次 fsync，不可串联放宽或自动重试。
