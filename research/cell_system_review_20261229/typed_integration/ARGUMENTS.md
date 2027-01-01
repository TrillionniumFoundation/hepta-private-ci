# Typed Cell 集成：条件性兼容与数值边界

## 1. 合法 Sparse 历史的保守扩展

比较旧主线的 None-role Sparse owner 与本次默认 `K = SparseConfig` owner。固定相同合法 definition、有序分区表、初始持久历史／witness、输入、encoder/model 输出、时钟与成本观测，以及对应持久操作结果。proposal 的完整 checkpoint 必须是原 tick 的合法转换结果。

对这些历史，checkpoint、decision 和 CJ03 字节保持：初始 definition 的 runtime、参数摘要、bundle、scope 编码未变；`CellKernelTickV1` 是原 `SparseTick` 别名。若前一步状态和历史边界相同，Sparse trait 实现继续调用原 `validate_sparse_frontier` 与未改的 `sparse_tick`，得到同一 checkpoint/signal。None-role 不新增 role seal；相同外部观测进入原校准、选择与 deadline 路径，得到同一 receipt。

新增 `validate_commit` 在 append 前重算并比较完整 checkpoint，对合法 proposal 通过而不修改输出。CJ03 字段、tag、顺序及摘要语义保持；lock、witness、reservation、CAS、poison、恢复次序沿用旧 owner。恢复以原 tick 和同一纯校验重建状态，不再次调用模型，故归纳到下一步。

这不包含旧实现曾接受、但无法合法重放的伪造 proposal；提前拒绝这些输入是修复本身。也不声称新增校验的真实墙钟耗时为零。冻结 Sparse 字节与旧日志冷恢复测试是实际执行证据，不代替全域机器证明。

## 2. Typed 与 mixed 的状态边界

`K::Checkpoint` 贯穿 snapshot、编码、admission、proposal、owner 和 replay；sealed trait 限制可安装内核，role seal 固定族／角色／定义身份。Mixed 分区在绑定时固定具体 kernel，错误 checkpoint kind 返回拒绝，不能改成 `None` 后重新初始化。revision 0 的能力从配置查询，不能从“尚无状态”猜为 Sparse。已有分区在 reopen 时不能换类型。

这些是状态与程序合同，不构成外部授权。异质历史读取、通用更新、真实宿主 typed 安装和全部后继采用仍须独立闭合。

## 3. TemporalTrace V1 的整数域与有界性

记 H=8·2^24；合法初态和 drive 属于整数区间 [-H,H]。首次状态等于 drive，后续为

    x_next = trunc_zero((tau*x + dt*d)/(tau+dt)),

其中 1≤tau≤86,400,000,000，dt 为严格正的 u64 时钟差。未截断值是 x 与 d 的凸组合，端点为整数，所以向零截断后仍在 [min(x,d),max(x,d)] 内。归纳得到所有状态在 [-H,H]。

分子绝对值至多 `(tau+dt)H`，在合法域内远低于 i128 上界。宽度至多256，预测误差绝对值和至多256·2H，处于 i64 域；每步及摘要工作为 O(width)。这些界适用于实际整数实现。

## 4. 有界不等于严格收缩：新的量化停滞反例

忽略截断时 a=tau/(tau+dt)<1。实际整数映射只能直接得到带扰动的界，例如

    |T(x,d)-T(y,e)| ≤ a|x-y| + (1-a)|d-e| + 2.

对同输入、同初态的未量化隐式 Euler 轨迹 z，单轨迹误差满足

    |x_next-z_next| ≤ a|x-z| + 1.

固定步长时累计量化误差小于 `(1-a^n)/(1-a)` 个 Q24 整数单位；变步长 dt≥1 时，可用 a_max=tau_max/(tau_max+1) 统一控制。不能删除截断扰动，进而把实数低通系数当成整数映射的严格收缩率。

合法反例：第一次 drive=0，随后 tau=86,400,000,000微秒、每步dt=1微秒、drive=2^24（物理幅度1）。每步商为 `trunc_zero(2^24/86,400,000,001)=0`，所以 V1 trace 永远为0。较小反例 tau=dt=1、drive=1 时，整数状态0和1均为固定点，唯一吸引子同样不成立。

这符合已冻结的 V1 数值语义，但限制其适用时间尺度。旧版本不能静默改公式，否则同一配置和历史会重放出不同状态。下一版本必须绑定新的配置与状态域，验证低位状态、极端时钟、误差界和真实 owner 冷恢复。

## 5. 后续 V2 的可实现设计界

令 F=2^37，在内部保存整数 X，表示 Q24 坐标的 X/F；drive 先提升为 D=F·d。合法内部状态与 D 绝对值至多2^64。避免计算可能溢出的 dt·D，使用

    s = i128(tau) + i128(dt)
    n = i128(tau) * (X-D)
    q = n / s; r = n % s; b = D+q
    next = b-1  if b>0 and r<0
           b+1  if b<0 and r>0
           b    otherwise

这与完整分子最终向零截断完全相同；余数修正不可省略。`|tau(X-D)|<2^102`，因此 i128 足够；时间加法必须先扩宽，负数投影必须用向零除法，不能用算术右移替代。

同初始化、同 drive／步长且 dt≥1 时，对未量化隐式 Euler 参考 z，有

    |X_n/F-z_n| ≤ (86,400,000,000+1)/2^37
                 = 0.628642737872724 个 Q24 最小单位。

证明：每步在高精度整数域的截断误差小于1，缩放后小于1/F；使用上一节递推和 a_max 的几何级数。最终再向零投影 `X/F` 增加小于1个单位，所以输出总误差小于1.628642737872724个单位。该界不包含隐式 Euler 相对连续时间方程的离散误差。

V2仍不能宣称完全无死区或严格收缩：drive=1个 Q24 单位、tau=T、dt=1时，X=F和X=F-T都可能是不动点。目标是给量化误差统一小界并修复 V1 的宏观停滞，不抹去仍然存在的最小单位效应。此节在阶段 B 是经过独立复核的设计推导，V2代码及执行证据另行交付。

## 6. 证据定位

固定来源见 [SOURCE_SELECTION.json](SOURCE_SELECTION.json)，实际348项测试和消费者编译见 [TEST_RESULT.json](TEST_RESULT.json)，独立审查见 [REVIEW.md](REVIEW.md)。本文件没有把低层正确性外推为深层信用、语义能力或一般 RSI 收敛。
