# Cell gain checker 与 HIA scalar primitive 独立复核

日期：2026-12-29。审阅者独立读取源码、冻结输入并使用 Fraction 重算。
仅新增本审阅及相邻理论文件；没有修改被审阅的 root 实现。

## 1. 固定审阅对象

| 文件 | 首次审阅 SHA-256 |
| --- | --- |
| tools/hcsn/cell_graph_20261229/gain_bounds.py | f2648ef493011b1d2bdb194e7d6bf9f59044a635d017d72e0bfba586fab90416 |
| tools/hcsn/cell_graph_20261229/build_hia.py | 0d37bc766aaf2082665bafad98d899fe23d9366afd34cad43b5883c503a167e2 |

冻结输入位于 [graph_gain/hia_inputs](graph_gain/hia_inputs)。
SOURCE_MANIFEST 中四份输入文件的长度与 SHA-256 均重新核对一致。
manifest 的 builder_sha256 与上表 build_hia.py 一致。
这些身份核对不认证远端机器、实际加载映像或外部执行回执。

## 2. 结论与待修正项

数学核心和 HIA 原语的有界整数公式正确。
首次审阅发现两个公开 Python API 边界问题；check_trace 的内部可信调用路径未因此产生错误接受。

| 项目 | 首次状态 | 影响与修正建议 |
| --- | --- | --- |
| 共同正权重、非负增益、q<1 | 通过 | 所有声明模式共用同一 w 和 q，未偷换逐模式范数。 |
| t-delay 旧读与滑动公平性 | 通过 | 事件 t 写入 t+1；last[i]=t+1 的比较没有一位偏差。 |
| 向上舍入及接受域内 u64 算术 | 通过 | 下文给出全域数值上界；实际机器实现仍需执行/精化证据。 |
| envelope 的 initial_excess | 待修正 | 公开入口接受 float 或负值；应解析为受限精确有理数并要求非负。 |
| rational 的字符串资源界 | 待修正 | 短科学计数法可先生成巨型整数再触发 bit 门；应在 Fraction 解析前限制语法或指数。 |
| HIA 舍入与图误差模型的连接 | 必须明确 | 实际整数递推需计入舍入残差；本地模块没有自动建立该桥接。 |

具体复现：bound.envelope(1.25,1) 返回 float，bound.envelope(-1,1) 返回 -1。
check_trace 使用 initial_excess 从已解析非负状态计算得到的合法 Fraction，因此不经过这两个异常输入。
但 envelope 是公开方法，其直接使用者不应依靠这个内部调用约定。
字符串长度不超过 80 字符不能约束类似 1eN 的展开大小；本审阅未执行危险的大指数输入。

## 3. 数学语义复核

GainBound 对每一模式和每一行核对 sum_j G_ij*w_j<=q*w_i。
noise_i/w_i 的跨模式最大值作为 R，steady_radius=R/(1-q)，与理论一致。
initial_excess 使用完整 D+1 行历史，中心化后取正部的最大值。
check_trace 对更新坐标核对单边增益不等式，对未更新坐标要求严格保持。
完整推导见 [ASYNC_THEORY.md](ASYNC_THEORY.md)。

有限前缀中，now>=B 时检查 last[i]>now-B。
这里 last[i] 存储最近一次更新后的状态时间，而不是事件编号。
所以该条件恰好表示最近 B 次转移都含有该坐标的一次更新。
对长度不足 B 的尾部不额外要求未来事件；返回值明确限定于已提供前缀。

独立构造的“仅对齐块公平”轨迹被正确拒绝：
B=2,D=1,q=1/2，仅 t mod 4 in {0,3} 更新。
该轨迹 e(15)=1/16，大于错误使用对齐块假设所导出的 1/32。
程序在更早处报告 sliding-window update fairness failed，未将其接受为有效轨迹。

返回结果的 scope 明确为 declared gain matrices and supplied finite trace only。
这很关键：比较不等式允许更小的任意状态，不会自动认证它来自真实宿主执行。
有限观测、未来公平性、真实模型全域增益和任务质量是不同性质。

## 4. HIA 原语的精确整数含义

输入是五个 u64：x、y、a、b、noise。
接受域为 x,y<=2^32-1，a+b<=49152，noise<=2^30-1。
接受时输出

\[
z=\left\lceil\frac{a x+b y}{65536}\right\rceil+noise.
\]

Core 先执行 checked sub guards、checked a+b，再乘法和向上舍入。
无符号输入保证 a,b>=0；a+b<=49152 自动给出各自的相同上界。
若 a+b 超过 u64，checked add 会 trap；数学参考也因总增益超界要求 trap。
当前可观察合同只区分 returned 与 trapped，不要求不同拒绝原因相同。
unused 的 check_x/check_y/check_noise/check_gain 仍必须保留 trap 效果；优化器不可把它们当纯死值删除。

对于接受域，令 N=a*x+b*y，则

\[
N\le49152(2^{32}-1)=211106232483840.
\]

N+65535<=211106232549375<2^48<2^64，因此舍入前的 checked 加法安全。
每个乘积与它们的和也均在该非负上界内。
右移 16 位等于 floor((N+65535)/65536)，正好为 ceil(N/65536)。
此外 ceil(N/65536)<=3*2^30，所以 z<=2^32-1。
原语在接受域内不仅无 u64 溢出，而且输出仍在声明的状态域内。

## 5. 舍入残差必须进入比较系统

将该整数输出解释为实际状态更新时，r=noise+delta，而非仅 noise。
这里 delta=ceil(N/65536)-N/65536，满足 0<=delta<=65535/65536。
例如 x=1,y=0,a=1,b=0,noise=0 返回 1，而实数仿射项为 1/65536。
又如 a=49152,x=1,y=b=noise=0，整数输出持续等于 1，不能套用 R=0 的趋零结论。
若原语只是生成保守误差上界，应在调用合同中明确这一用途。
本原语是新的独立 scalar 入口，没有证明或修复 TemporalTrace V2 borrowed-buffer 入口。

## 6. 本次实际独立执行

| 检查 | 实际结果 | 能说明什么 |
| --- | --- | --- |
| 冻结输入身份 | 4/4 长度及 SHA-256 匹配，builder 匹配 | 当前准备材料的身份一致。 |
| 另写 Fraction 规格重算 workload | 512/512 一致；501 returned、11 trapped | 保存的期望值与独立有理数公式一致。 |
| 本地按顺序解释 16 个 Core op | 512/512 一致，包含 unused trap guards | JSON Core 的局部操作序列符合这些向量。 |
| 对齐块公平性反例 | 被 sliding-window gate 拒绝 | 没有误把固定分块计数作为公平性。 |
| envelope 非精确 / 负输入 | 两例均被接受 | 首次审阅的公开 API 边界缺口可复现。 |

本地解释不是实际 HIA 原生执行，也不是全输入独立 lowering refinement。
512 个向量不能代替所有 u64 输入上的精化证明；上文算术界与实机证据也应分开记账。
objective 允许 unchanged 且 min_improvement_ratio=0；其用途是正确性资格，不能声称性能提高。
cost_policy 的 external_costs_complete=false、expected_invocations=0 不支持延迟或摊销成本收益声明。
实际 admission、编码核验、精化、装载执行和回读由 root 的独立运行回执确认。

## 7. 复核更新

### 7.1 两个公开 API 问题已修复

2026-12-29 再次读取修订源码并独立运行针对性检查，确认第 2 节的两项待修正问题闭合。
首次发现记录保留为历史；当前结论以本节的精确身份为准。

| 当前复核对象 | SHA-256 |
| --- | --- |
| gain_bounds.py | 8daf68668902208e48ce5d1846c7b25dee0e2817674b1cca8021e0282488e246 |
| qualify.py | c8e8925885c528f50865e5bc99b32fcb51018da01e305183f34c6c2669ab1e96 |
| test_gain_bounds.py | f8d7bfab2f79887d428cdcf27a371707b7f657fe4d381295850c102db695c6dd |
| build_hia.py | 0d37bc766aaf2082665bafad98d899fe23d9366afd34cad43b5883c503a167e2 |
| graph_gain/PROTOCOL.md | 7f3c59c1b41cfd449bb9fe224fb64d7d2fbb38836530cef05c8c8862b02be9ac |

rational 在 Fraction 解析前只接受有界整数或 p/q 字符串，拒绝小数、科学计数法及空白。
80 字符门与该语法共同限制了字符串解析展开，不再依靠解析后的 bit 门阻止指数放大。
envelope 拒绝浮点、bool 及负值，并保持精确 Fraction 运算。
已构造的非负 Fraction 允许超过 256 bit，用于输入之间运算所得的宽派生比值；这是明确的接口选择。
独立重验了上述拒绝情形，以及 Fraction(2^300,3) 的精确计算，没有重现原缺口。

### 7.2 qualify 生成器与理论条件一致

两模式分别为自身/环邻居增益 (1/2,1/4) 和 (5/8,1/8)，每行和都恰为 3/4。
共同权重全为 1；模式可任意切换而不改变该共同范数。
同步每步更新 7 坐标，B=1；轮转更新 (t+seed) mod 7，任意连续 7 步恰覆盖所有坐标。
每条读边的延迟处于 0..D；显式初始历史包含 -D,...,0 全部时刻。
生成器使用整数 ceil 加 0..8 噪声；这两种模式的舍入残差最多为 7/8。
因此 r=9 是保守但有效的扰动界，S=9/(1-3/4)=36，与协议一致。
其余坐标保留当前值，未发生隐藏重置、出生或异维迁移。

固定组合为 4 个 seed × 4 个 D × 2 种 schedule，共 32 条，每条 420 转移。
有效 RNG seed 为 20261229+101*seed+1009*D+轮转指示量；独立核算 32 个值互不相同。
完整协议应产生 13,440 次转移及 16*420*7+16*420=53,760 次坐标更新。
生成器没有择优种子或失败重采样；check_trace 抛错会中止，不会写出 all_checked=true 的完整汇总。
源码 manifest 固定四个 Python 源文件，trace 同时保存 gzip 与解压后摘要。
这些确定性来源和记录支持复算，不使 32 条合成轨迹成为真实 Cell 收敛性的统计证据。

### 7.3 本次独立小样本执行

执行环境 Python 3.12.16；未调用 check_trace 或 envelope 来判定以下四条轨迹。
审阅代码从 mode 独立重建整数分子/分母，使用显式时间键访问 t-d，
逐坐标逆推出噪声，直接检查每个滑动窗口的更新集合，并单独计算理论包络。

| seed | D | 调度 | 转移 | 坐标更新 | 独立重验 |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | synchronous | 420 | 2,940 | 通过 |
| 0 | 9 | round_robin | 420 | 420 | 通过 |
| 97 | 9 | synchronous | 420 | 2,940 | 通过 |
| 97 | 0 | round_robin | 420 | 420 | 通过 |
| 合计 | — | — | 1,680 | 6,720 | 全部通过 |

四条轨迹均实际观察到噪声最大值 8 和舍入残差最大值 7/8。
本次执行纯内存完成，没有覆盖或写入 root 的正式结果目录。
本文不将这四条轨迹计为 32 条正式资格运行；完整运行及远端身份以 root 的独立回执为准。
在上述源码身份和明确范围内，未发现新的数学语义、计数或错误成功声明问题。
