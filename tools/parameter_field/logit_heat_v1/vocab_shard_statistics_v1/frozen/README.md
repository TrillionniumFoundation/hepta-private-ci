# Vocabulary shard statistics v1

本包只实现实际 logits 端点的列分片统计、身份与覆盖校验、整 job 输入文件计数，以及独立 synthetic 验证。它不下载或加载模型、不发起远端任务、不训练、不修改 runtime profile。

## 固定统计协议

共同 manifest 包含 parent、candidate、hidden 的身份，endpoint dtype、算术 profile、完整 row ID 顺序、可选标签、词表大小和精确列划分。列集合必须恰好覆盖全部词表一次。参考上限：50304 词、每批 16 行、8 片、每片 12576 列；正式四 worker 计划仍必须在独立执行协议中固定，不能因预算失败自动增加任务。

每片实际输入为 little-endian F32 或 F64 的 row-major parent/candidate 端点字节。核心检查精确长度和有限值；支持不等宽及非连续列 ID。它不把两份相同 dtype 的数组当作已证明来自指定模型的证据；正式 worker 还须核验 head shard、hidden、candidate 和实际计算源的文件身份。

对每行、每片 \(s\)，返回
\[
m_{ks}=\max_{v\in S_s}r_{kv},\quad
a_{ks}=\sum_{v\in S_s}\exp(r_{kv}-m_{ks}),\quad k=0,1,
\]
\[
b_s=\sum_{v\in S_s}\exp(r_{0v}-m_{0s})(r_{1v}-r_{0v}).
\]
还返回各端点 argmax、唯一 label owner 的两个 logit、排除目标后的 rival maximum 与 token ID。所有并列最大值都选择全局最小 token ID。空片及非有限端点拒绝；仅含 label 的单列片允许 local rival 为 None，但整个词表至少两列。

合并使用
\[
M_k=\max_sm_{ks},\quad A_k=\sum_s e^{m_{ks}-M_k}a_{ks},\quad
\log Z_k=M_k+\log A_k,
\]
\[
\mathbb E_{p_0}\delta=
\frac{\sum_s e^{m_{0s}-M_0}b_s}{A_0}.
\]
于是
\[
\mathrm{KL}(p_0\|p_1)=\log Z_1-\log Z_0-\mathbb E_{p_0}\delta,
\]
\[
\mathrm{NLL}_k=\log Z_k-r_{ky},\quad
F'(0)=\mathbb E_{p_0}\delta-\delta_y,\quad
\Delta\mathrm{NLL}=\mathrm{KL}+F'(0).
\]
不能平均局部 softmax 或局部 KL。数字运算使用 binary64 math.exp/log 及有符号 math.fsum，固定 shard ID 顺序，不裁剪小负 KL。这是普通浮点参考，不提供向外误差界。

## 接口

core.summarize(manifest, shard_id, columns, parent_bytes, candidate_bytes) 产生一个 worker 的统计消息。

core.merge(manifest, messages) 要求每个注册 shard 恰好一份消息，逐项验证 parent/candidate/hidden、dtype、row、列 IDs 及唯一标签 owner，然后输出完整词表 logZ、NLL、KL、方向导数、argmax 和 target margin。到达顺序可以不同，归约顺序固定。

core.account_job_payload(directory) 对专用目录的全部普通文件计数和摘要，包括源代码、所有输入及额外 metadata，要求每文件 ≤4 MiB、整个目录 ≤8 MiB。它不提交任务，不代表 runtime 已授权，也不覆盖实际传输 envelope 或其他平台限制；这些仍需在提交前按当前正式 profile 检查。外层不得遗漏目录之外实际发送的输入。

## 实际端点与计算范围

delta 来源于实际 parent/candidate 端点之差。F32 加法舍入后消失的改变量不能继续当作实际增量。

列分片改变 GEMM 形状，可能改变 BLAS 的浮点归约。相同 dtype 本身不保证与此前整 head 计算逐字节一致。本协议统计的是这些实际分片端点共同定义的 full-vocabulary 结果；要与旧整 head 端点比较，必须另行记录数值差异或验证所固定 kernel 的一致性。

F′ 只描述端点间的实数 logit 直线，不能直接替代重新执行带舍入的参数缩放程序的导数。标签为 None 的保护行不产生虚构 NLL。

本包没有实现梯度训练或反向传播；统计能合并不证明原始任意 Transformer 权重可逆，也不证明物理分布式加速或数据隐私。

## 每 job 与总成本

50304×128 F32 head 原始字节共 25,755,648。四等分为每份 12,576 列：

| 项 | 字节数 |
|---|---:|
| 每 worker 原始 head | 6,438,912，约 6.140625 MiB |
| 两个原始半文件各自 | 3,219,456 |
| 若各 NPY header 为 128 字节，两文件总量 | 6,439,168 |
| 8 MiB 中剩余给 source/hidden/centers/coefficients/metadata | 1,949,440 |

NPY header 数是计划格式成本，正式准入以实际文件大小为准。head 每文件满足 4 MiB 不等于整个 job 满足 8 MiB。

例如 40×12576 dense F32 residual coefficients 本身需要 2,012,160 字节，已超过上表剩余预算。稀疏 active columns 可以减少这部分：40×16 F32 coefficients 只占 2,560 字节，但其他输入仍须全部计入。不能静默调大 cap、额外拆分任务、从未申报远端下载缺失输入，或忽略 offline 策略。

未来正式执行须分别记录四个独立 worker job 的输入、CPU、墙钟和输出成本，并累加总传输；不得将四个独立账本写成单 job 8 MiB 闭环。这里只列具体实现的成本，不给出普遍通信下界。

## 冻结与唯一一次 synthetic 执行

文件 PROTOCOL.json 预先固定 14 组检查、全部 fixture 源码、误差阈值与失败保留策略。independent_oracle.py 用 100-digit Decimal 在完整词表归一化，并直接求 \(\sum p\log(p/q)\)；不导入生产 core，也不借生产合并恒等式来重算 KL。

run_once.py 的 prepare 子命令只做源码语法检查、复制与摘要，不运行 suite。随后先提交冻结源码及 FROZEN_MANIFEST.json，再使用该 Git commit 调用 run 子命令。独占 SCIENCE_STARTED.json 和 run_0001 目录阻止同目录重复开始。所有失败保留，不改 fixture 或阈值后覆盖第一结果。

执行状态、全部 case 数值、实际 synthetic 端点字节、负例拒绝原因和环境写入 run_0001/result.json。冻结 README 时尚未执行测试，不能据此提前宣称通过。

## 已有工作归属

词表并行 cross-entropy 属于已有 tensor-parallel 技术。参见 Shoeybi 等的 [Megatron-LM 论文](https://arxiv.org/abs/1909.08053) 和 [NVIDIA Megatron Core 0.20.1 正式接口文档](https://docs.nvidia.com/megatron-core/developer-guide/0.20.1/apidocs/core/core.tensor_parallel.cross_entropy.html)。

本包的具体工作是把两个真实保存端点的 KL/方向统计、唯一标签所有权、列/row/parent 身份、确定 tie、预算拒绝与独立验证组合成一个窄协议。它不把已有的分片 logsumexp 原理作为新算法，也不把 synthetic 检查当作 Colab 物理部署结果。
