# 旧 RR 确认与新主门的核函数、风险量及输入人口映射

本核查只读已经冻结的源码和原件，不新增神经调用、种子 issue、参数更新或 alpha reservation。它回答“风险核是否换了”和“两个风险均值能否直接等同”两个问题。实际 240 个旧确认 case 的 PP/PQ/QQ 分解、原公开输入频数和主门 541 个块的统计由相邻 compute 原件分别记录，本文件不以源码推测代替那些读回。

## 已确认的核本体

旧 `proper_joint_rb_v1.loss._scalar_records` 的 `joint` 分支与主门 `proper_kernel.parent_native_kernel` 都调用同一个 `proper_joint_data_v1.kernel_intervals.pair_record(left, right, ("image", "audio", "video", "text"))`。本次实际 AI395 只读进程对五个核心原件给出的 SHA，与本地冻结源逐个一致，进程 exit code 为 0；原 stdout 与进程状态保存在本目录。

设交付后实际可读回的完整输出为 \(y=(I,A,V,a,s)\)：

| 分量 | 原件字母表及形状 | 使用的平方距离 |
|---|---|---|
| 图像 | uint8，\(3\times16\times16\) | \(d_I=\sum (I-I')^2/(768\cdot255^2)\) |
| 音频 | int16，1024 样本，范围 \([-32767,32767]\) | \(d_A=\sum (A-A')^2/(1024\cdot32767^2)\) |
| 视频 | uint8，\(4\times3\times16\times16\) | \(d_V=\sum (V-V')^2/(3072\cdot255^2)\) |
| 文字 | 两个 int64 类别，action 0–62、sound 0–16 | \(d_T=\mathbf1[a\ne a']+\mathbf1[s\ne s']\) |

文字相当于每个类别头的 one-hot 除以 \(\sqrt2\) 后计算平方距离，所以每个不相等的头贡献 1。它不是自然语言语义距离。文字文件是 `action=<i>;sound=<j>` 加换行。物理模态先按原 codec 转成离散字母表；这里没有更换量化器或把连续输出当作原交付结果。

\[
D(y,y')=d_I+d_A+d_V+d_T,\qquad
k(y,y')=\frac13\sum_{\sigma\in\{1/10,3/10,1\}}
\exp\!\left[-\frac{D(y,y')}{2\sigma^2}\right].
\]

三种带宽各占 \(1/3\)。四个模态距离的系数各为 1，联合距离不再除以 4。图像、音频、视频在各自模态内部按坐标数取平均；文本两个头的差异求和。允许字母表给出 \(0\le D\le1+4+1+2=8\)。

`pair_record` 用 int64 受控整数求和及 Fraction 得到精确距离；指数采用有理 Taylor 包络、192 位向外舍入及重复平方。它同时保留原 CPU `math.exp` 比较值，并要求每个原件上的绝对误差不超过 \(10^{-12}\)。旧训练表使用这些 CPU 常数；主门使用向外区间。因此这里证明的是同一个注册核公式、字母表和调用参数，没有声称两种统计实现逐 bit 相同。

## 实际四粒子风险与其他分数的区别

给定公开输入 \(x\)，令 \(y_1,\dots,y_4\) 是四条指定原路径 `(0,0,0)` 的实际 sampled-text 完整输出，\(Q_x=\sum_jq_j\delta_{t_j}\) 是原冻结完整目标 law。两条 native joint 路径都以以下形式评价：

\[
\widehat R_k(x)=\underbrace{\frac16\sum_{i<l}k(y_i,y_l)}_{PP}
-2\underbrace{\frac14\sum_i\sum_jq_jk(y_i,t_j)}_{PQ}
+\underbrace{\sum_{j,l}q_jq_lk(t_j,t_l)}_{QQ}.
\]

主门保留完整 QQ，因为其命题是绝对风险小于 \(0.65\)。旧 `joint,target_rb` 也保留实际学生文字并积分完整 Q；`rr_training_case.py` 将它记录为 `joint_sampled_text`。旧摘要中的 `joint` 则取 `joint,target_text_rb`：它还将学生文字按模型返回的两头 binary64 概率表积分。原源码明确保留这些表的实际质量缺陷，并明确不把这个有限表多项式称为整个 rounded/PRNG 原程序的精确条件平均。它不能代替主门的 native sampled-text 风险。

旧 `marginal` 另定义 \(k_{avg}=\frac14\sum_m k_m\)，其中每个 \(k_m\) 只用本模态距离，再做三带宽平均。它一般不等于把四模态距离相加后再取指数的 \(k\)。`raw`、`text_rb` 还使用两个采样目标；不能与 full-Q 版本直接混名。

原 `RISK_LOSS.json.gz` 足以在不调用模型的条件下重建精确有限表分解。设其中风险的 `exact_actual_mass_binary64_kernel_linear_value` 为 \(R\)，四个 score 系数同字段的和为 \(C\)，从完整 target-target 表及精确 q 复算 \(Q=QQ\)，则：

\[
PP=C-R+Q,\qquad PQ=\frac C2-R+Q,\qquad R=PP-2PQ+Q.
\]

原因是求和四个系数时，每个 PP 对被计两次，每个 PQ 项计一次，即 \(C=2PP-2PQ\)。对 `marginal` 必须先重建父程序 `math.fsum(four_cpu_values)/4` 的 binary64 常数，再转 Fraction；直接把四个 Fraction 平均会把有限 CPU 运算顺序换掉。该分解重建的是保存的精确有限表线性参考，原 `actual_cpu_hex` 与该参考的差另列，不把二者混为同 bit 实现。

## 公开输入的确切生成机制

`TargetTable.public(mask, seed)` 没有对种子直接取 config 的模数。它先调用 `weighted_index(self.priors, seed)`：

1. 原数据给出 64 个配置：4 个 shape、4 个 tone、2 个 position、2 个 phase。
2. shape 先验为 \((11/20,1/4,3/20,1/20)\)，tone 为 \((2/5,3/10,1/5,1/10)\)，position 与 phase 各二等分。
3. 64 个配置概率的共同分母为 800。每配置的整数 counts 依序为 `[44]*4+[33]*4+[22]*4+[11]*4+[20]*4+[15]*4+[10]*4+[5]*4+[12]*4+[9]*4+[6]*4+[3]*4+[4]*4+[3]*4+[2]*4+[1]*4`。
4. 新建 owned `random.Random(seed)`，调用一次 `randrange(800)`，按累计整数 counts 选择配置，然后读取已经冻结的 `(mask, config)` public NPZ。

不存在新连续 latent 渲染；64 个模板、960 个 `(mask,config)` 投影最终合并为 560 个完整 public 字节等价类。模型只收到七个公开字段，不收到配置 id、抽样日志或 posterior。

设 \(F_m(c)\) 是公开投影，\(c(s)\) 是上述 CPython 种子映射。主门注册输入 law 是：

\[
\nu_{seed}(x)=\frac1{15\cdot2^{63}}
\sum_{m=1}^{15}\#\{s\in[0,2^{63}):F_m(c(s))=x\}.
\]

这是精确的有限种子 pushforward 定义；它不是“已枚举全部 \(2^{63}\) 个种子”。只有另行证明 seed-to-randrange 的各整数原像数，才可把此质量换成解析先验的 \(\sum_{c:F_m(c)=x}\pi_c/15\)。当前没有这样的证明，主门协议也明确没有声称二者精确相等。

这里的 \(Q_x\) 始终由原解析先验在完整 public 字节等价类上条件化后固定定义。它是目标映射，不从主门观察到的 config 经验频数重新估计，也没有被宣称为 \(\nu_{seed}\) 下隐藏配置的重新推导 posterior。

## 旧确认 grid 与新主门不是同一输入权重表

旧 RR 研究 `study_plan.case` 的确认集合精确固定为 120 个 index，`mask=index%15+1`；每个 mask 恰好 8 个输入。输入种子是以下固定 JSON 编码的 SHA256 前 8 字节按 big endian 解释，再模 \(2^{63}\)：

`[schema + '/CONFIRMATION/public-' + str(index), mask, 'input', []]`

这里的模只用于 hash 转 63 位种子，不是 renderer 选配置的步骤。旧 core/emission/辅助 shape 的坐标也由冻结 namespace 确定。旧研究自己将确认区间标为描述性，不以这个固定循环 grid 作为 fresh-IID 主门样本。

新主门每个 block 独立用 `secrets.randbelow(15)+1` 抽 mask，再独立 `secrets.randbits(63)` 抽 public seed；core/emission 每个地址也直接获得新 63 位整数。它允许碰撞和重复，不去重、不替换 seed。主门随机源的数学独立性仍是其统计结论的前提，不能由地址 hash 唯一性证明。

本目录 `OLD_GRID_SOURCE_RECOMPUTATION.json` 在本机 Python 3.12.16 对原函数逐 case 重算旧确定性登记，得到 shape 计数 `[54,36,25,5]`、tone `[47,32,29,12]`，mask 均为 8。随后在实际 AI395 Python 环境读取全部原件，661 个 owned renderer draw 与原源码逐项重放完全相等；旧 120 个源码重算的 seed/config/integer-draw 也逐项匹配原 `INPUT.json`。旧 shape0 频数 45% 与解析先验 55% 的差异确实存在，但它不足以解释完整风险均值差。

因此，两个已观察均值的差不能只归因为核更换、学生文字 RB，或者只归为随机方差。它需要同时展示实际 mask/public/config 覆盖、同一分层上的风险分解，以及剩余 core/emission 波动。事后诊断不修改既有候选、主门阈值、种子、停止时点或 alpha。

## 全原件人口读回结果

唯一原进程 `1a25bdff16a-e37d-23fd7` 首跑 exit 0，未调用模型或发起随机 issue。它保存并读回 1997 个原件：旧两 shard 的 RESULTS、120 个 CASE/INPUT、对应 ancestor 的 120 个 INPUT、新主门全部 541 个 ISSUED/INPUT/OBSERVATION，以及 12 份原源码/协议。旧 ancestor 与 candidate 的 120 组 INPUT 完全一致。整个 archive 已取回本地，1997 个 snapshot 的大小与 SHA 再次全部核对通过。

| 原件集合 | 旧固定确认 120 | 新主门 541 |
|---|---:|---:|
| native sampled-text 风险均值 | 0.6761708622825238 | 0.5836169670126581 |
| shape0/1/2/3 计数 | 54 / 36 / 25 / 5 | 297 / 127 / 87 / 30 |
| tone0/1/2/3 计数 | 47 / 32 / 29 / 12 | 222 / 153 / 114 / 52 |
| 出现的 config 数 | 48 | 62 |
| 出现的 `(mask, public_sha)` 数 | 93 | 252 |
| 位于共同 64 个 public 等价类中的样本比例 | 87/120 = 72.5% | 199/541 ≈ 36.78% |

新均值比旧均值低约 0.0925538953。为了描述频数变化，我们对全部都有支持的分层使用恒等式：

\[
\bar r_{new}-\bar r_{old}
=\sum_g(w_{new,g}-w_{old,g})\bar r_{old,g}
+\sum_gw_{new,g}(\bar r_{new,g}-\bar r_{old,g}).
\]

| 分层 | 仅换频数、保留旧层均值的贡献 | 同层均值变化项 |
|---|---:|---:|
| mask | −0.0158313365 | −0.0767225588 |
| shape | −0.0113875652 | −0.0811663301 |
| tone | +0.0007119839 | −0.0932658792 |

这些三种分层相互重叠，贡献不能相加。层内项还混合更细 public 配置构成和不同 core/emission 观测；它不是纯噪声方差，也不是一个学习效果估计。精确 public 分层有大量未共同观测的组，因此没有虚构缺失层均值或作完整 public 重加权。新风险使用原向外区间的中点作这里的描述性分解，原 interval width 同时保存在 RESULT；主门判定仍使用其原上端点。

原 `RESULT.json` SHA 为 `e75b70920237915da01131932567108b0f6ede841d360bad95da73ef04785be4`；完整 `RAW_READBACK.tar.xz` SHA 为 `8ae1b1d8ce6a66cf5b623670c1c0641469daff7a357c4206149018fbe8d6118b`。逐原件绝对路径、大小、SHA、精确 Fraction 分层结果及每个 case 的记录都在 RESULT，原 bytes 与执行源码在 archive。

## 覆盖边界

本核查覆盖核函数本体、原量化与文本表示、两条 native 风险接线、有限表分解代数、输入生成机制及固定确认登记。它不证明 CPython/OS 随机机制的数学独立性，不证明 seed pushforward 等于解析 latent 先验，不把均值差自动解释为学习效果，也不把本次受控 64-template 任务推广为自然语言或自然媒体能力。
