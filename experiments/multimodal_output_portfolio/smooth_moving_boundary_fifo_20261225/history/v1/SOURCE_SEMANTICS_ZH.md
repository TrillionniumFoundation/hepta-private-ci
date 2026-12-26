# 移动边界 / reset / FIFO 与真实 full400 的逐项语义对照

## 固定读取范围

本次只读使用 commit `bd714104183b16ba6d117dac911b0aaced50e9f1`，共全文读取 10 件原文。每件原文均保存在会话工具存储中；SOURCE_BINDINGS.json 绑定路径、Git blob、UTF-8 字节数和 SHA256。没有读取新 ROG 文件、运行程序或修改原 profile。

| 代码事实 | 对应连续语义 | 新稿范围 / 尚需补齐 |
|---|---|---|
| active 的相对速度为 MU − velocity | \(y=x-b(t)\), \(\nu=\mu-\dot b\) | 已由坐标变换证明；随机 Brownian 边界不在范围 |
| 固定 LENGTH=2，cell center 相对于 b | 物理区间 \((b,b+2)\) 两端同步平移 | 不可替换成右端固定的自由边界问题 |
| b_new=old b+DT*v | 一拍末的新边界 | 当前原生是 Euler；不是直接输入任意连续轨迹的 oracle |
| 旧 active 的 left kill 进入新 age[N−1] | 左达后开始固定 refractory | 事件时间记在本拍末，严格再等 N 拍 |
| old age[0] × deposit(b_new) 加入 new active | 释放时使用当前边界坐标 | 原物理 reset 恒 .2；可变 r(t_release) 是新扩展 |
| 已释放质量不再执行本拍 stencil | release 在拍末，下一拍才活动 | 不能对 release 同拍双推进 |
| right kill 加到旧 escape | 右达永久吸收 | 不可并入左 reset law 或条件化掉 |
| active+age+escape 每 cell 验质量 | 连续总质量 1 | 浮点校验容差不是实数逐字守恒 |
| phase 用 (k+.5)DT | cell-center remaining-age 读出 | 队列原子 release 尚需 (k+1)DT，二者不等同 |
| phase 使用当前 b 的 frozen-style 闭式特征 | 可计算的状态特征 | 不是非自治未来首次达的真实 posterior |
| BoundaryCursor 保存整个 State | 完整 active/age/escape 连续推进 | boundary-only head 不能倒推为内部只保留 boundary |
| A/B 调整五维 driver，推进 16 ticks | 控制边界反馈的驱动 | 不调整物理 dt 或 tau |
| init/finish 各一次，段推进事务式提交 | 同一 owner / carry | 失败尝试的实际成本不因 rollback 消失 |
| Prepared400 提供 root15 不可变读取，消费 owner 执行完整 route | 有限 root 控制接口 | caller-declared tests 不是 HIA 实际测试证明 |
| learned initial adapter 可产生一般 full-law state | 初始 active / age / escape 可能非 Dirac | 新参考若只用 Dirac 初值，不能宣称覆盖所有 learned state |
| token softmax、pixel sigmoid / round、随机 token | 输出层与可见随机化 | 不属于本稿 active diffusion 的状态噪声 |

## 一拍的精确实数矩阵

写 \(h=\mathrm{DT}\), \(\delta=\mathrm{SPACING}\), \(D=\mathrm{SIGMA}^2/2\)，
\(a_\pm=D/\delta^2\pm(\mu-v)/(2\delta)\), \(k_\partial=2D/\delta^2\)。

旧 active 第 j 列的流向是：保留 \(1-h(\text{向右率}+\text{向左率})\)，内部向邻格率 \(h a_+\)、\(h a_-\)；在最左/最右用 \(h k_\partial\) 流到 age 队尾 / escape，而非继续使用内部漂移率。独立 fixed_operator.py 的 full_transition 是同一列质量语义。

在 release 时，沉积中心为 \(z_{n+1}=.2-b_{n+1}\)。B3 支持点位于 cell-centered 格点，四权重非负；实算术和为一。Rust 仍以实际浮点和作归一化。源的形状平滑性是 B3 的性质；不提供对最终整数 token/像素的经典微分。

## 真实 clock：一个事件的逐时刻读法

若第 \(n\to n+1\) 拍得到左事件质量 m，则：

- \(t_{n+1}\)：m 位于新队列 index N−1；
- \(t_{n+2}\)：index N−2；
- \(t_{n+N}\)：index 0；
- \(t_{n+N+1}\)：释放到该时刻的新 frame。

从事件记账时刻 \(t_{n+1}\) 起的等待是 Nh，不是 (N−1)h 或 (N+1)h。独立 frozen fifo_impulse 采用同一事件时间约定。初始 index k 对应还有 (k+1) 拍，读出 cell center 与实际 release 不能混淆。

## profile / 成本互不替代

原 all-boundary actor 的 cap38：真实一次 init、每访问节点一次 actor、每 A/B 十六 tick、最终一次 paired head；generation2 仍执行 actor 数值后强制 Emit。静态 route 跳过 actor。Prepared400 cap39 则是另一个 root15 / caller-declared-test 费用合同，最后 root feature 37/38 是训练特征常数，不是 cap39 账本坐标。后续 HIA floor cap40 是第三个独立合同；本次 10 文件审计不重新读取其已资格证据，不把它与 cap38/39 合并。

本稿没有根据连续 PDE 推导新的单位价格、硬件时间、HIA F64 能力或训练优势。

## 哪些是新问题

1. **移动物理 reset。** 原接口固定 RESET=.2。新 r(t) 需要显式时间/路径输入和独立 profile；采用 release-time，不能把 hit-time r(t−tau) 悄悄替入。
2. **可见反馈而不是外生路径。** 原 Model::step 的 target 依赖当前 full law、相邻边界和输入。其连续闭环适定性、参数切向和数值统一稳定性另待证明。
3. **真实输入的分段切换。** 原 driver 可每段更换。若边界仍连续、速度分段光滑，可以分段使用新证明；若边界跳跃则要新增 swept-mass 规则。
4. **原 phase 特征的解释。** 新非自治真实 hitting law 由两时刻 kernel 和 FIFO 更新形成；把当前 b 代入旧 frozen 公式只是一项特征定义。
5. **连续极限。** 冻结端点 gamma 证明不能直接处理时变系数。新源/切向弱一致性加同网格 l1 稳定只是部件，没有证明整个 full400 二阶收敛。
6. **初态。** 本稿正解构造可处理明确的 active/age 初始测度；未来接 learned initializer 时要保留其真实参数导数、mass/provenance 和边界兼容，不能把初态默认为 reset Dirac。

## 审计身份

这是实际 Git 原文的独立读审与数学推导。10 件全部全文读过；没有运行其中任何函数、导入数值模块、重做旧资格、发起原生/HIA/云作业。原冻结源和历史结果未改。
