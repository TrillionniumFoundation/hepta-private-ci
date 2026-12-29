# natural400 core v3：连续整树接口资格

本候选仅证明一个固定合成输入上的接口一致性。它使用已发表的 core v3、实际 state-to-head 来源入口及原始 F64 qvi_batch；没有自然 bank、监督目标、C0 系数、硬媒体质量、训练、HIA 或 Rust 执行。本程序的 `Step.target` 是已有物理方程的内部边界驱动量，不是监督标签。两行 4×768 单位向量是确定的合成夹具；重复使用同一旧合成 Memory 不声称它们来自该 raw 输入的真实 foundation encoder。

## 1. 固定连续探针

完整动态树有 21 个节点、20 条边。每条边实际执行 16 个完整400状态 tick。对按深度和路径排序的第 i 节点，固定节点权重为 (i+1)/231。每个连续块的正弦系数先按 L1 归一，再乘预先指定的块权重：

- 四个 head 输出各 1/8；
- 非终端 actor logits 为 1/8；强制 Emit 的存储零 logits 对应零 cotangent；
- 两个内部 innovation 的 plus 概率各 1/16；
- boundary/active/age/escape 四个完整状态块各 1/16。

每个状态块的系数不是共同常数，避免把质量守恒恒等式误当作梯度检测。两个 innovation action 均有非零系数；actor 系数不是共同平移。强制终端 logits 仍保留完整实际返回，critic 中对应项严格为零。所有系数与参数、标签、路径概率及实际数值结果无关。动态每图实际计算 199 个线性块与一次 fsum。本资格不加 path reach 权重，因此它不是递归 NDU 或 CE 目标的梯度证明。

## 2. 链式法则

head 的 VJP 先经过原 affine/tanh，numeric 块 tanh 导数只应用一次；actor-logit 和 innovation-probability 两条链得到可见 15 维输入条。它们前8维与 head feature bar 合并后通过实际 readout，得到 boundary/active/age/escape 全 carry；中间5维进入共享 encoded 输入。固定 clock 两维没有参数切向。

逆深度处理20条真实边时，child 的完整 carry 作为 q.pullback 的 terminal，17×2×8 额外边界 credit 为零。每个 held-input bar 对16tick求和，一份进入共享 encoded 输入，一份经过 OFFSET*tanh(driver_raw+sign*DELTA) 进入实际 driver。所有20段的 body bar 加到同一76参数块。最后恰一次 initial_pullback 把根 carry 传播至初态 body、8×6 adapter 和 encoded 输入，再恰一次 input.pullback 汇总12,409输入参数；不能省略或重复 initial 的沉积链。

参数共 12,409 + 812,736 + 182 = 825,327 字。body76、adapter48、driver10、actor45+3 的182字全部属于声明范围。kernel 的32字是固定环境，不被列为可训练参数；其对可见输入的 VJP 仍真实传播。

## 3. 固定有限差分

17方向覆盖4输入参数块、8 head weight/bias 块及5控制块。base+每方向两侧为35个动态整树；body/driver 两方向增加 h/2 两侧，合计39图。h=2^-13，第二步长2^-14；所有方向均预先固定 L2 归一正弦。判据固定为 abs(AD-FD) <= 1e-8 + 2e-5*max(abs(AD),abs(FD))。这是工程资格门，不是区间误差证明或任意IEEE输入正确性定理。第二步长保存截断趋势，但不根据结果调门、不要求受舍入影响的误差严格单调。

一次完整 VJP 返回所有参数数组和 embedding/missing bars。保存每个参数块的范数、方向点积，以及每一侧全部199个 critic 分量；不把总误差小解释为各独立目标项的 VJP 已分别证明。17方向不是825327坐标的穷举。

## 4. 静态与身份

三项静态检查增加3个实际静态图和1次显式 initial_state：改变前68 body、driver10、actor48不改变静态物理/head/encoded/readout字；改变末8初态参数产生非零边界变化；静态返回的全初态与显式 initial_state 原字一致。静态 clock 是共同动态参考，不是真实静态余额；本资格没有读取 clock 的 C0。

九项只读拒绝分别破坏 input owner、head words、edge identity、trace parameters/initial/inputs/terminal、forward ledger及readout state。使用不同内容的合法输入 owner，不把同字节副本错误地宣称为新身份。只读校验不执行新模型。拒绝请求、异常、所有被改字均先保存。

## 5. 保全与计数边界

原885v3保持不变。独立 HN4PK01 pack 增加 immutable bytes kind4，保留 Memory.raw；np.save 原字、完整类型/别名结构和内容地址沿用已有方案。每个函数原请求/返回单独编号；q.step 请求通过原 rollout 请求、前一个原 Step 与完整请求字哈希绑定，每个完成 tick 在下一 tick 前独立保全。逆向 q.pullback 是原单函数；完成段可由固定16长度计320 tick，但中途异常的逆向 tick 数未知，不写零。

所有模型调用/tick/返回/拒绝都有实际计数。fixture、正弦方向、hash、拷贝、普通验证算术和I/O由实际 wall/CPU计费，不称计数表为穷尽所有FLOP的账本。父函数 elapsed 包含其子调用记录，不用于宣称纯计算加速。部署抽象价保持 static15/dynamic16,34,52；完整离线树的12480批tick不与单条部署路径混算。

读回一次检查完整 prefix 所有 pack/record 的 SHA，再完全展开 fixture、critic bars、完整VJP与42个Tree（45项）；不导入被保存类、不重算模型。完整原件仍包含所有中间图和失败前缀。6个新增存储组先运行，任何失败终止本版本；旧885/25/28/10资格不重演。
