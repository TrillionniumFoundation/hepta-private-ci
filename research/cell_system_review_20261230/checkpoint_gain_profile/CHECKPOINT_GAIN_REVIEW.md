# CHECKPOINT_GAIN_REVIEW — 独立只读审查

日期：2026-12-30。审阅者：cell_neuroscience；producer：hia_graph_audit。审阅对象是 derive_checkpoint_gain.py、公开保存的 run_001、固定源码及 HCSN_PARAMETER_GAIN_DERIVATION.md。**在本次限定范围内可接受，未发现需要修改既有数值、重跑分析或阻断发表的实质问题。**

本审阅没有读取私有 NPZ 或私有 manifest，没有导入/执行被审脚本，没有重新求 tensor 范数、参数增益或 horizon，没有运行模型、训练、native/HIA 或旧 flow/T 实验。执行过的是公开文件读取、字节身份核对、保留记录结构比较和静态数学审查。原始载荷检验的实际执行证据来自 producer 已保留的 run_001；本审阅不把它冒称为第二次独立复现。

## 1. 固定来源及原 tensor 清单绑定

| 对象 | 核对身份 |
|---|---|
| 固定 Git commit | 2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b |
| derive_checkpoint_gain.py / run 内脚本快照 | 4e2ca36c56ffe71dbe0af868b727be742b8ef0708a86ef61d8d34049823a752b |
| INPUT_IDENTITIES.json / run 内快照 | 91dc5abc2d10c6db408ff040e22e2f1e1bf2f4d90e55d233af76b57519776c5f |
| 固定 commit 原 QUALIFICATION.json | cf74e11b989b8bd06c741231570e73380bf35f3a4dc7b49ca6627ae71181ba0e |
| 实际 model.py 规范化源码 | 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3 |
| 实际 config.py 规范化源码 | 82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e |

我通过只读 git show 读取上述固定 commit 的 `research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/actual/results/QUALIFICATION.json`，重新核对其文件 SHA 与公开 identities 声明相符。该记录的 `result.original_parameters_before` 与本次 `original_parameter_inventory` 整个对象完全相等；原资格的 before/after inventory 也完全相等。不是只比较一个未经重算的总摘要。

公开 inventory 的 32 个名称、shape、raw byte count 和各自 SHA 与 TENSOR_VALIDATION.json 的 32 项逐一匹配；PROFILE.json 的 16 项 block 参数 caps 又逐项等于所保留的 observed_norm 对象。脚本和 identities 的顶层文件均与 run_001 字节相同。上述 model/config 文件来自 `../flow_gain_validation/source_reference/`，本次重新核对其 SHA 与脚本固定常量相同。

此链路支持“这次分析绑定原资格参数清单”的结论。原件 payload SHA 与私有 manifest 的对应，是 run_001 的历史执行记录；本审阅按要求没有重新读取这些原件。原 inventory 汇总 digest 与原 manifest chunk 文件 digest 的历史序列化合同没有在这里重算，producer 已明确将相应字段标为 false；这一证据边界应继续保留。

## 2. 解码、精确 F32 范数与布局

静态审阅 read_regular、verify_and_measure、decode_npy_v1、tensor_norm 后，未发现该固定 profile 的解码/范数错误：

- 整份公开 identities 先固定 SHA；两份私有输入的长度及整文件 SHA 在解析前核对。只读 descriptor 检查 regular file、长度及前后文件身份；输出使用 exclusive create，已有运行目录拒绝复用。
- NPZ 必须恰有 32 个唯一、预期名称的 ZIP_STORED 成员。每项要求 NPY v1、little-endian F32、C-order、明确 shape 和精确 payload extent；以 ast.literal_eval 解析 header，没有反序列化模型对象或执行 header 代码。
- 所有 F32 均须有限。有限二进制 F32 的精度和指数范围可被 Python 二进制 float 精确容纳，再经 Fraction.from_float 得到精确有理值；不存在先用浮点累加行和再转换的精度损失。零符号不影响范数，原始字节身份仍由 payload SHA 区分。
- 向量范数取最大绝对坐标，矩阵范数取最大绝对行和。模型使用 nn.Linear，weight 布局为 [output,input]，与 C-order 行切片一致，因此这是推导所需的诱导无穷范数。
- 只对两个 block 的 drive/time/gate/out 的 8 个矩阵及 8 个 bias 计算研究域 caps。input projection 和七个 head 的原始身份仍核对，但没有把它们计入可变 block 参数。

原模型/config 的 parameter_manifest 明确给出相同的 2 层、64 宽、32 维输入和七个 4 维 head 布局。保留结果报告 37,212 个有限 F32 标量、36,992 个非零值；这些是原 smoke 参数物化/验证的计数，不是训练获得的能力指标。

## 3. P12：8001 的意义与残差上界

配置中的 epsilon 使用 Python float 的精确二进制值：

\[
\epsilon=4722366482869645/4722366482869645213696.
\]

脚本的 ceil_sqrt 先取整数平方根候选，再用整数乘法做上界及前一整数不足检查。保留输出给出

\[
8000^2\epsilon-64=-3339/1152921504606846976<0,
\]

而 8001 的对应差为正。因此 **8001 是所选 sqrt(64/epsilon) 解析包络的最小整数上界**。它不是实际模型 Jacobian 的实测值，也不声称是 RMS 的最优 Lipschitz 常数。B=ceil(sqrt(64))+1=9 与 bias 差的加一项一致。

q、Ld、Lt 与 r 按 P12 使用精确 Fraction 构造，q<r<1 的判定没有依赖显示小数。rms_eps、dt_min、dt_max 的二进制配置值被保留，而不是擅自换成十进制 1/1000000 或 1/20。

实际 config.py 的默认残差表达式为 layers**(-.5)，两层时约 0.7071。脚本采用 rho_bar=1；这是正系数比较式的保守上界，并非改配置。R、S、J 及后续 D、T、参数列对正 rho 单调，故这个替换在理想实数比较中有效。计算默认 rho 的 Python float 只用于显示/范围检查，没有作为未经资格的精确上界使用。

此处资格属于以这些参数值解释的理想实数方程；它没有覆盖实际 tensor 运算中 epsilon/duration 的 dtype 转换、RMS square/mean 的溢出、乘加舍入或机器状态盒误差。README 和 PROFILE 已明确保留这个边界。

## 4. 实际层顺序、参数列与普通范数 C

HCSNBlock.forward 的顺序与被用公式一致：无参数 RMS → drive/time/gate 预激活 → renewal 状态推进 → gate 与 6(b−3/8) 相乘 → out 矩阵及其 bias → 正残差。_forward_blocks 将较低层同 token 的输出作为更高层输入；heads 在该 recurrent state 更新后计算。

本 profile 固定 input projection 与配置，比较两条相同外部输入轨迹，所以首层输入差为零。P6 的 J 保留 drive/time 的直接参数项、gate 项、out 矩阵项和 out bias 项，19/4 没有漏掉。D 的索引正确：D[0]=D_1=0；两层状态列分别使用 D_1、D_2；D_3 是最终 hidden activation 的参数界，不是第三个 recurrent state。

T 为非负下三角，v 的递归分母 r−q 严格为正，脚本检查每个 r*v−T*v 都等于 r−q。γ 使用整个 T 的加权行界，未误用局部 q_l。普通范数与加权范数分别保留：

| 量 | 保存输出的显示近似 | 正确解释 |
|---|---:|---|
| 普通状态比较增益（T 的最大行和） | 590.0388230716 | 保守上界未小于 1，不等于证明真实模型不稳定 |
| 普通参数列最大值 | 65974.177513513 | 参数误差到普通状态范数的上界 |
| γ | 0.9878046255836508 | E=max_l e_l/v_l 下的共同状态界 |
| α | 8.8875 | 同一加权单位下的参数到状态界 |
| C=max(v)/min(v) | 48304.1834918690 | 换回普通范数必须保留的常数 |

因此不能把加权 α 与未换算的普通状态 β 直接组合。当前 α 由首层参数项主导；这也说明最终 α 数字本身不能代替逐层 J/D/A_par 的完整性检查。脚本已输出这些完整中间项，未只保存最终 max。

源码 editable_sites 还允许 input projection 和 heads，但本分析只覆盖声明的 block 子域。更新 input projection 会破坏首层输入差为零的条件；把 heads/动作反馈进环境也需要新增闭环分析，不能借当前状态 profile 自动覆盖。

## 5. 879 是严格的包络阈值

minimum_horizon 的比较式是

\[
C_{num}r_{num}^{N}<C_{den}r_{den}^{N},
\]

全部用精确整数。C≥1、0<r<1 保证此谓词对 N 单调；倍增先找真/假区间，再整数二分，最后分别检查 N−1 和 N。搜索超出固定分析上限会失败，不会截断成一个伪成功步数。

保留记录的相邻判断是 C*r^878≥1 和 C*r^879<1，故 **879 为该 C、r 包络的最小非负整数阈值**。源代码的严格不等号、相邻检查和搜索不变量正确；本审阅没有重新计算这两次大整数幂或重新运行二分。

它要求相同输入、相同外生参数路径和共同域等原推导条件。879 不等于实际网络首次收缩的时间、任务恢复时间、训练代数或学习成功指标。数据记录使用的是较保守的 r 包络，而不是把 γ、局部 q_l 或机器轨迹混写成同一个量。

## 6. Q24：向上、分域、保留未知 G

q24_upper 的公式为 ceil(numerator*2^24/denominator)，对非负分数正确；随后精确检查 x≤raw/2^24<x+2^(-24)。没有先转 float，没有把域外 raw 截断。

| 字段 | 保留的上取整 raw |
|---|---:|
| local q_l，仅作局部信息 | 16368016 |
| coupled q=γ | 16572612 |
| 更保守 r | 16572616 |
| weighted α | 149107508 |

contractive 字段要求 raw≤2^24−1，其他增益字段要求 raw≤2^32−1；非负性和 u64 可表示性也被分别记录。当前这四个字段各自落在相应域内。字段可表示不代表联合小增益谓词成立；β、p 为 null，joint_guard_qualification 为 null，small_gain_predicate_evaluated=false，native/kernel 调用为 0，处理正确。

当前没有真实 G 的共同 β/p、完整 optimizer/资格迹慢状态、执行顺序与域保持证据。不能填零代替未知项，也不能将 HOLD 分支或离散采用器默认视为 p<1。本 profile 没有这样做。

## 7. 零 bias cap 与研究域

各矩阵/bias cap 直接等于原 checkpoint 的精确观测范数，定义的是零中心范数球；不是 checkpoint 周围任意半径的可编辑邻域，也不是现有生产 mutation policy。两层 out bias 的 cap 都为零，因此 Θ 中它们只能等于零；任一非零更新即离开当前域。

P6 仍保留一般 out bias 扰动项，在该受限域中只是较松的上界，数学上有效。它不赋予非零 bias 更新的权限。若改域，应先固定新的 cap 和其资格，再更新相应 profile；不能继续把本次 observed caps 当成实际 G 已保持的条件。

两层范数相同也不表示 tensor 相同；原始身份仍各自保留。读取真实权重只解决了这个固定参数域输入的来源，没有把初始化材料升级成已训练系统或真实 RSI 证据。

## 8. 实质纠正项与结果身份

**实质纠正项：未发现。** 无需修改被审脚本、PROFILE、MINIMUM_HORIZON、Q24 数字或任何 run_001 记录，也没有建议增加一次执行。需继续保留的条件是：严格的公开身份链、限定 block 域、零 bias cap 的含义、普通范数 C、理想实数/机器语义区别，以及未知 G。

本次审阅前 checkpoint_gain_profile/MANIFEST.json 的 SHA 为 `4ab17c8f149c58e33f80501f5e0b79aae3c3fc80ffe47c0b919f6bc508d1d209`。其中原有 10 项 artifact 的 bytes/SHA 均重新核对一致。按 root 授权只新增本审阅文件及其 manifest 条目，并更新条目数/总字节；既有条目和 run_001 的所有字节保持不变。

本审阅自身的模型、权重原件读取、数值脚本、horizon 搜索、native/HIA、训练、optimizer 和旧实验执行计数均为 0。producer 的历史一次分析及其成本仍由原 RESULT.json 单独记录，未被此审阅重复计数。
