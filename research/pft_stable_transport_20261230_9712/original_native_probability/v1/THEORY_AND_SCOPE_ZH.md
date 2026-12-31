# 封存原 native logits 的严格实数 softmax 界

日期：2026-12-30（美国东部时间）。版本：独立只读审计 v1。

## 要证明的命题

输入是已封存的 `candidate_logits`，严格要求 little-endian float32、形状 `(6,7)`、全有限，且其原始 C-order bytes SHA 与原 native 结果一致。目标槽位来自同一原始输入包的 int64 `(6,)` 数组，并另核数组 SHA。

把每个 binary32 值精确嵌入实数。对每组给定目标槽位 t，审计检验：

1. t 是这 7 个已存 logits 的严格唯一 argmax。
2. 对这些精确提升的实数 logits，数学 softmax 的目标概率至少为 9/10。

这里不调用模型，不重播 scorer，不读取权重数组，不修正 logits，不重新训练。它不是对整个浮点计算图相对理想实数网络的误差证明；也不证明部署端另一个 softmax 实现的舍入结果。本数据此前已经暴露，共 3 个历史样本及其 2 种槽位顺序，因此 6 组不是 6 个独立持出样本。

## 精确提升、argmax 与 range reduction

binary32 的每个有限值都可精确表示为 binary64。`float(value).as_integer_ratio()` 返回该值的精确有理数；后续差值均由 Fraction 相减，没有先做浮点相减。

对其他槽位 j 定义 x_j = l_t - l_j。任何 x_j <= 0 都导致严格 argmax 门失败；任何 x_j > 64 都拒绝本协议，不能截断或静默换方法。合法 x_j 重复除以 2，得到 t_j <= 1/2。因为 x_j <= 64，最多需要 7 次折半。

设折半次数为 k，则 exp(-x_j) = exp(-t_j)^(2^k)。x=0 只用于低层合成控制；真实严格 argmax 审计要求所有目标差为正。

## 交错泰勒界

令 S_n(t) = sum_{r=0}^n (-t)^r/r!。在 0 <= t <= 1/2 上，项绝对值逐项不增，因此交错级数余项定理给出：

S_33(t) <= exp(-t) <= S_32(t)。

两个端点都是由精确 Fraction 运算得到的有理数。S_33(t) 非负；实现还明确核验 0 <= S_33 <= S_32 <= 1。

令 q=2^-128。把下界向下舍入到 q 的整数倍，把上界向上舍入到 q 的整数倍：

D(a) = floor(a/q) q，U(a) = ceil(a/q) q。

由初始精确交错界构造 L_0=D(S_33)、U_0=U(S_32)。随后执行 k 次：

L_(r+1)=D(L_r^2)，U_(r+1)=U(U_r^2)。

平方在非负区间单调，且 D(a)<=a<=U(a)，所以归纳得到 L_k <= exp(-x_j) <= U_k。每次平方后都恢复为分母整除 2^128 的 dyadic，避免分母随着反复平方膨胀。舍入方向由整数除法实现，没有依赖浮点 rounding mode。

代码另外限制规范化 Fraction 的分子/分母最大位数为 8192；这是对规范化有理数的操作门，不声称测量 Python Fraction 内部全部临时整数。发生越界时保留 attempted/completed 与已观察位数，拒绝而不近似替换。

## softmax 的严格区间

目标项归一化后，目标概率为：\np_t = 1 / (1 + sum_{j!=t} exp(-x_j))。

每项满足 L_j <= exp(-x_j) <= U_j，因此：

1 / (1 + sum U_j) <= p_t <= 1 / (1 + sum L_j)。

两个概率端点仍是精确有理数。通过下界与 9/10 的有理数比较判断是否通过；不会把十进制打印值、float64 softmax 或 Decimal 数值对照当作严格证明。

## 身份与只读装载

协议同时绑定三份原件的完整 bytes/SHA：原 native arrays、原始输入 NPZ 和原 native JSON。还绑定 logits 数组 SHA、目标槽位数组 SHA、原 source manifest、原 protocol、原 construction seal 及原 native 结构通过标志。原候选 NPZ 身份作为谱系保留，不被打开。

文件以单一 bytes 快照读取并核 hash；NPZ 从这个已核快照的 BytesIO 解码，避免“先 hash 文件、随后重开另一个版本”的窗口。文件必须为单链接普通文件，读取前后的 inode/size/mtime/ctime 不变，末级 symlink 被拒绝。NPZ 拒绝重复、嵌套及过多成员，并限制总解压尺寸。

实际只解码两个数组：candidate_logits 和 target_slots。整个 ZIP 的 bytes SHA 核验属于字节读取，不等于解码其中的权重、encoder 特征或其他数组。公开结果报告原始读取字节数及数组加载计数，不把它们解释为底层文件系统的物理 I/O。

四份源文件在审计前与审计后都核验完整身份。实际代码从已核验的 core 源 bytes 编译；源文件在运算期间改变，即使 36 个指数项和 6 组数学计算完成，也必须使整体审计失败。

## 控制、成本与失败

首轮合成资格一次通过 31/31：15 个 Decimal180 指数数值对照点（含 0、subnormal 尺度、1/2 边界及 64）、6 组独立 Decimal softmax、平移不变性、binary32 正负零和 subnormal 精确提升，以及严格 argmax、阈值未达、形状、dtype、非有限值、原件 hash、源 hash、目标 hash、协议、重复 JSON/NPZ、源执行后变化等拒绝门。

Decimal 只是独立数值 oracle；形式方向依据上述有理数证明。低层 `exp_negative` 是共享 trace 的内部运算，它本身不拥有整次任务的 lifecycle；调用方 `execute_groups` 或 runner 负责把异常标记为 failed。合成位数门确认第三项尝试失败时前两项完成计数保留。完整 runner 确认第三组错误保留前两组已完成计数。源变化测试在全部 36 项/6 组计算后被拒绝且计数未归零。

operator 使用新独立子进程，先设置单核 affinity、512 MiB RLIMIT_AS、30 秒 CPU 与 16 MiB 单文件限制，再执行任何科学 imports；wall 上限 40 秒。这里不加载 Torch，故可使用地址空间限制。operator 成本涵盖 child imports 与最终产物写入；内层成本不含最后序列化，二者相互包含，禁止相加。没有计费账单，货币费用为 null。

普通异常会保存完整已发生计数、失败类型、私有 witness、进度与成本。硬杀、OS 崩溃或写入失败可能只留下最新已落盘的阶段进度；不能把缺失的尾部记录当成未发生计算。无结果或失败结果不得自动改 key 或重试真实数据。

## 冻结边界

源、31 项控制结果和实际请求已冻结；实际请求目标为新审计版本的空输出目录。冻结时真实审计次数为 0。根代理完成 source/protocol/controls 审阅后，才运行该唯一实际只读审计。原 native JSON 的 strict flag 不会被改写，新严格结果通过原文字节 SHA 与之相连。
