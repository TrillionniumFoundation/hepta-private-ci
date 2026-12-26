# 固定两标签、两可见分支的精确 dyadic H0/H1/H2 原生合同

## 1. 实施范围与信息边界

本片承接执行前设计 `NEXT_MOMENT_H12_DESIGN_ZH.md`（14,416 字节，SHA256 `e634768a97269af737606a9d4f956e49a0269d37a3c40ae355b44508657473ae`），只实现固定的 h∈{0,1,2} 额外未来阶段。h=2 包含当前动作和之后两个阶段。它是对已声明被动有限模型的精确功能切片，不读取旧 D/E trace、新观测、训练数据、未来真实事件或未来真实 payload。

未来 kernel 仅由当前 hidden tag 决定，与真实/理想 Memory 及实际所选动作无关。未来策略看到且只看到 `(observation,payload)` 历史；共享同一对可见值的隐藏来源必须先合并，再取动作最小值。当前 belief 已吸收当前观测。未来阶段顺序是：隐藏事件更新理想 first/latest → 产生可见对 → 选择并作用于实际 Memory → 计损失。实际动作不会反向改变外生 kernel。

保持旧 `finite_future_v1`、`moment_future_v1`、`unnormalized_moment_v1` 和 `moment_h0_native_v1` 全部字节不变。本片没有通用规划搜索、无限时域、真实 MEM/owner commit、产品 scorer/evaluator 签发、默认 HIA 服务配置或 RSI 结论。

## 2. 精确输入域

- 两个 tag，编号 0、1；每 tag 七个未归一化整数矩 `(W,Vf,Mf,Sf,Vl,Ml,Sl)`。总根质量 W0+W1≤16，允许零行与零总质量。这里 W 是有理测度的比例，不要求它来自 W 个等权样本。
- 整数 payload/实际 first/latest 在 `[-L,L]`，L∈[1,2048]。实际 validity 为 0/1；无效实际 Memory 必须 first=latest=0。理想 first/latest 有配对 validity，Vf=Vl≤W。
- 每 slot 的无效数值贡献为零。V=0 时 M=S=0；V>0 时 `|M|≤LV`，令 k=floor(M/V)，必须满足 `(2k+1)M−k(k+1)V≤S≤L²V`。这是整数 payload 的精确矩凸包，而非只检查方差非负。
- 两个可见对 z=0,1 必须按 `(o_z,p_z)` 严格字典序排列；`o_z` 是无符号整数 0..15，payload 是 `[-L,L]` 的整数。允许相同 observation 搭配不同 payload；不允许重复对。此域与旧 `Edge.observation<16` 完全相容。零概率的可见分支仍有合法 wire 值。
- 24 个非负整数系数 `k[g,g',event,z]≤Q`，Q∈{1,2,4}；每个 source 的 12 项和恰为 Q，包括根质量为零的 source。事件 0=HOLD、1=WRITE、2=RESET。
- 折扣 `γ=G/R`，R∈{1,2}、0≤G≤R；允许 0/2、2/2 等未约分表示。成本 `λ=p/v`，1≤v≤2²²、0≤p≤v。所有表示均为精确有理数，不采用 Q24 舍入、浮点、概率截断或饱和。

Q 的两位分母范围不覆盖旧参考中的 1/3、1/6 或任意稀有分支；多于两个 tag、两个可见对、h>2 也不在此 ABI 中。不能将不支持的模型静默量化后称为同一模型。

## 3. 转移与动作值证明

HOLD 的理想矩保持不变；RESET 保留 W 而将其余六矩清零。WRITE 的 payload 为 x，执行：

`T_WRITE(W,Vf,Mf,Sf,Vl,Ml,Sl) = (W,W,Mf+x(W−Vf),Sf+x²(W−Vf),W,xW,x²W)`。

实际动作的调用数逐字沿用旧参考：HOLD=2；WRITE 在已有有效 first 时为 4，否则为 5；RESET=4。这些数只是未来真实 MEM 调用成本的投影，本资格只调用数值核，不执行这些 MEM 操作。

对一个可见分支和目标 tag，整数转移输出

`J_z[g'] = Σ_(g,e) k[g,g',e,z] T_(e,p_z)(X_g)`。

J_z 是真实未归一化子测度的 Q 倍。深度 d 的整数行代表 `Q^d μ_history`；跨全部深度 d 可见历史的质量和恰为 `Q^d Wroot`。聚合按目标 tag 保留来源相关性。若先把 tag 合并，下一步 kernel 通常无法恢复；协议保留同总体七矩、不同 tag 关联的具体反例。

设实际动作后的两数值为 y_f、y_l，配对 validity 为 b。即时整数值为

`I_a(X) = v [Σ_slot(y²W−2yM+S) + L² Σ_slot(bW+V−2bV)] + 2L²p·calls_a·W`。

共同正分母 `D0=10L²v`。因此 I_a/D0 正好是原始质量 W 乘期望记忆损失与 λ·calls/5，无任何舍入。设 A=QR，则

`F_0=I`，

`F_h(X,m,x,a)=A^h I_a(X,m,x)+G Σ_z min_b F_(h−1)(J_z, m_after(a,x), p_z,b)`，

`D_h=D0 A^h`。

归纳：子整数输入已乘 Q，而 F_(h−1) 对质量齐次；除以 D_h 后，其未来项是 `(G/R) Σ_z Vbar_(h−1)(μ_z)`。不得再乘一次分支概率，也不需要除子质量。隐藏事件与来源在 J_z 内先合并；只有可见历史之后才能取 min。

正质量时，三个成本及 tie 次序与旧参考完全一致：`F/D_h=Wroot·normalized_cost=16·unnormalized_cost(root_mass=Wroot/16)`。严格 `<` 更新最佳动作，平局按 HOLD、WRITE、RESET 顺序。零总质量在完整输入校验后给出三个零值、形式动作 HOLD、positive_mass=0；资格记录的 host_action 为 null，实际产品不得据此发出可执行动作。

γ=0 的 h=1/2 输入仍必须通过全部 kernel、每 tag 矩、可见值与 ABI 校验。校验通过后才允许跳过未来数值运算，保留 D_h 及按 A^h 同比例放大的分子。

## 4. 无符号表示与各中间前缀界

数值 wire 使用 `K+x`，K=2048；有符号均值使用 `B+M`，B=2²³。独立 Python 参考直接用有符号整数和负数 floor；HIA 的 hull 用 `|M|` 的对称公式。先分支求幅度，固定 12 位商搜索覆盖 0..2048，再计算 `k²V+(2k+1)(|M|−kV)`，与有符号 floor 下界相同。

入口先检查长度，再读取 54 个 u64；第一阶段只比较常量界，不对未知大输入相乘。下一阶段进行依赖界与行和，随后才计算四个 hull。所有 bool.and/or 的操作数自身已安全，不依赖短路来避免非法运算。

深度 d≤2 的质量最多 `16·4^d≤256`；故 `|M|≤2¹⁹`、`S≤2³⁰`。预测器把均值拆为非负 P/N：选择 max/min 后再作减法，避免 eager 分支中出现负数；WRITE 的每个 P/N≤L·W。乘 kernel 并累加时，每个前缀≤L·Q·父总质量。编码 `B+P−N` 始终安全，B 足以覆盖最深 N。两个 tag 的编码均值聚合为 `(B+M0)+(B+M1)−B`，每个前缀也非负且<2²⁵。

数值平方 helper 使用 U=K+y、T=B+M：

`P=U²W+K²W+2BU+2KT+S`，

`N=2KUW+2UT+2KB`，

`P−N=y²W−2yM+S`。

对 W≤256，U≤4096，T≤B+2¹⁹，各正项及累加前缀 P、N 均<2³⁸；最终 P≥N 由合法矩代表的非负平方期望保证。实际 validity 差用已知 `V≤W` 的 W−V 或 V，绝不先做会下溢的有符号式。

两 slot 数值项≤8L²W，validity 项≤2W，calls≤5、p≤v，因此 `0≤I_a≤20L²vW`。不可把最深 W=256 和根 h=2 的全部放大因子同时使用：在根总时域 2 中，深度 d、剩余 r=2−d 的 `A^r I` 上界分别是 `20·2⁵⁴`、`20·2⁵³`、`20·2⁵²`。未来加和使用子总质量 Q·父质量，G≤R，所以整个根 F≤`60·2⁵⁴<2⁶⁰`。全部成本累加项非负，每个前缀≤最终 F。`0<D_h≤10·2⁵⁰<2⁵⁴`。所有运算使用 checked u64；不以 wrap/saturate 实现数值合同，cast 只用于已界定宽度与 ABI 类型。

## 5. ABI、错误与资源门槛

新 profile `cell.moment-horizon.dyadic.v1` 使用 `f0(readbuf,mutbuf,mutbuf)->u32`，输入 432 字节、输出 96 字节、workspace 0 字节。三个缓冲区均须是有效、同步调用期内活着且按借用规则互不冲突的外部 allocation。

| u64 下标 | 含义 |
|---|---|
| 0..7 | schema=1, L,h,Q,G,R,p,v |
| 8..11 | K+实际 first, K+实际 latest, validity, K+当前 payload |
| 12..15 | o0,K+p0,o1,K+p1 |
| 16..22、23..29 | 各 tag 的 W,Vf,B+Mf,Sf,Vl,B+Ml,Sl |
| 30..53 | `30+(((g·2+g')·3+event)·2+z)` 对应的 k |

成功输出 12 个 little-endian u64：`(1,action,Fhold,Fwrite,Freset,D_h,Wroot,positive_mass,h,Q,R,G)`，Core 返回 96。非法 Core 输入返回 `0xffffffff`，不改输入、输出、workspace 或 guard。合法输出全部计算完成后才进入唯一 12-store 写块；这不是对进程崩溃、硬件故障或恶意并发写的事务原子性保证。

使用现有 direct borrowed-byte wrapper，独立上限为每个借用 extent≤512；原 H0 consumer 的 128 上限不改。外部 C 返回值是 **u64**：高 32 位是 ABI status，低 32 位是 Core 返回值。包装层 extent 拒绝是 `1<<32`，不进入 Core；调用器必须读取完整 u64。资格的 513 字节边界采用真实分配的缓冲区，不构造无效地址。

f0 是校验/编排；f1 是 select；f2 是 hull；f3 是平方；f4 是单可见分支的双 tag 转移；f5 是三动作即时值；f6 是一层未来值。内部多返回值只供 Core helper 使用。现有 backend 会导出 f0 与其既有标量 f1/f2/f3 包装；本片外部调用合同仅为 f0，其余 helper 的内部数学前置条件不得当作外部任意输入接口。

固定树至多 43 个决策节点、129 个即时动作值、6 次单可见预测，7 个历史 belief 各 14 矩共 784 字节逻辑数值。**784 不是 native frame、Python 内存或总驻留空间。** 实际构建必须读取 `image.function_frames`：7 个函数各 frame≤65536，生成 CFG 与 helper call graph 无环，成功 f0 路径的 `64-byte wrapper+16 + Σ(frame+16)`≤65536。该估计计入 return address/saved rbp，排除 ctypes/loader、宿主 Python 与 trap abort。实测门槛失败必须保留失败、另版修订，不能删 gate。

## 6. 独立 oracle 与预注册资格

独立整数 reference 不导入 HIA、生成器或 native；使用有符号公式完整核对 12 输出字。正质量另比较三个冻结 Fraction 参考；零质量只调用原未归一化参考的 root_mass=0 分支。每个可行边际用相邻整数构造最小二阶矩分布、端点 ±L 构造最大二阶矩分布，再按固定系数混合，至多四个 payload 原子。给定 tag 的有效 first/latest 取该边际的一个独立耦合，另外保留 invalid 原子；这只构造一个有相同七矩的代表，不假设真实两 slot 独立。

根 full posterior≤34 原子。两步中原始 valid pair≤32；新增 first 最多来自 8 个初始 first 或 2 个未来 payload，latest 为 2 个未来 payload，≤20 对，再加 invalid，按两个 tag 粗界≤106，低于旧 Belief 的 128 上限。资格必须检查实际 peak_support≤106、从 full posterior 折叠的逐 tag 矩等于原矩。

执行前固定 1416 合法（1308 正质量、108 零质量）+112 Core 拒绝+3 wrapper extent 拒绝，合计 1531 个 native entry 调用，每个仅一次。旧 H0 完整前 64 输出字节比较 472 次；Fraction 计划调用 4032 次、动作值比较 12096 项；48 组等价 Q/R 表示，每组 6 个，完成 240 次对首项比较。拒绝组含 γ 基准为 1、0 的相同坏输入；`g_above_r` 会覆盖 γ 字段，其他 kernel/data 拒绝在最终 G=0 时仍须拒绝。零质量另有 8 个坏输入，防止用零成本绕过校验。

三类实际成本独立记录：ROG direct emit/link；Colab 宿主 Fraction/文件/hash；目标 f0 调用。Core 合法/拒绝与包装层拒绝分别计数。保存每个 native attempt/return、完整三缓冲 guard 前后、所有案例 wire、各 Fraction 成本与计数。未知调用结果不根据进程退出补齐，保留失败；无自动重试或追加案例。

## 7. 构建身份与结论边界

编译来源固定 `TrillionniumFoundation/Hepta@ef784f65c50bcc3c72ffffbb715caadcf0f96b44`，完整 431 个既有 task-owned source/resources 用 SHA256 核对。调用公开 `assemble_program`、`emit_program_machine`、`compile_program_machine`，直接产出 Linux x86-64 机器码；GNU ld 仅链接。沿用合法独立安装，不调用默认 scalar 服务，不更改共享安装或 policy。任何非空 HEPTA_HIA_* 选择均停止并保留，不清除后绕行。

本片实际构建路线是该固定版本公开 Python direct emitter；不是 B3 self-hosted 编译器执行，不将旧 B3 来源混称为本次构建身份。编译器自身明确 self_hosted=false、backend_refinement_proved=false。新物件在构建时不执行；只有 source/protocol 独立审查与明确 GO 后才执行资格。最终 formatter 由父任务统一处理，不在格式后重跑科学资格。

通过后仅支持“这些固定案例和明确 ABI 域的实际原生值与三个精确参考一致”。不证明普遍 compiler refinement、跨平台正确性、时延改进、D 上收益、默认部署、动作来源可信、生产状态交易、一般自主学习或 RSI。
