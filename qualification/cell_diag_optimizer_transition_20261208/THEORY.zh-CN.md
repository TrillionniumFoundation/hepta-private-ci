# 延迟教学的优化器转移：固定协议与合同证明

状态：2026-12-08 22:49:30 UTC 在首次新 Model import、构造和 campaign 之前冻结。具体门与预算见 PLAN.json；本文件不预记实验结果。

## 要闭合的具体问题

#8217/#8221 给出了固定参数及显式跨版本目标下的 raw derivative proposal；这些产物尚不实际更新参数。
本研究补“哪个完整训练状态、用哪份目标梯度、产生哪个候选版本”，不是反称原导数身份缺少 Adam 动量就是错误。

原始 Model 固定于 #8223 `eb22bd412a654c31e5037ce669291dec370dff1c`，SHA `bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b`。
新候选只把原 fit_step 中算完 loss/grads 后的完整尾段搬入一个私有 _apply_gradients 方法。
fit_step 仍先调用原 loss_and_grads，再调用这个唯一尾段；proposal consumer 也调用同一真实方法，不另抄 Adam、不替换梯度函数。
MECHANICAL_PROOF.json 记录原尾段 AST、原求导调用及所有其他方法的相等性。原 bbf3 源继续作为独立执行 oracle。

## 两种不同身份

固定参数目标的梯度 g(θ;history,target) 不依赖 m/v；现 trace 的 source/config/params/layout/steps 身份足够描述其既定范围。
一次 Adam 转移还依赖完整 S=(θ,m,v,t)、lr、clip、算法源码及参数迭代顺序。后者影响实际浮点范数求和顺序，不能只靠无序参数集合。
新 transition digest 另外绑定全部 p/m/v 原字节、steps、parameter_order 与原导数身份。
候选记录绑定输入 transition、实际 raw proposal/ticket/目标、控制参数、输出 transition 与真实 Model.save 的文件 SHA。
这些是字节承诺和明确的本地合同，不证明梯度真实性、外部保管、独立评估或生产授权。

在同一环境和相同 dtype/迭代顺序下，重构前后相同 S 和相同源码算得的 g 沿用同样操作次序，故期望逐字相等。
这一严格门用于 original.fit_step 对 refactored.fit_step。
trace 与 BPTT 的浮点加法次序可略异；trace-consumer 的最终 p/m/v 用事先固定容差比较，不能冒称整个 API 必须 bitwise。

## 相同导数身份不足以确定 Adam 转移的反例

两份允许的研究状态具有相同 θ、steps=1、源码和实际目标；只令 by[0] 的 m 分别为 +1/4 与 −1/4，v 都为1/8。
其他 p/m/v 完全相同。这是显式控制的 optimizer-state 对照，不宣称两者来自相同训练历史。
同一真实二分类 class0 梯度 g₀∈(−1,0) 可供两者使用；计划验证该例的 clip=5 未触发。
下一 m 分别为 9/40+g₀/10 与 −9/40+g₀/10，前者严格正、后者严格负；下一 v=999/8000+g₀²/1000>0。
steps 变为2，偏差修正分母相同。因此实际 by[0] 更新方向相反，尽管其 derivative identity 完全相同。
实验用 math.sqrt 的一坐标闭式独立核对新 m/v 和参数，并保留完整真实数组。
该例证明 transition identity 必须区分动量；它不表示原梯度应当依赖动量。

## 延迟反馈时究竟是哪一个目标

从 θ₁ 的完整已记录 history 冻结旧 ticket。标签缺失时保持 pending；不把缺失反馈制造为 zero-loss 教学。
期间另一个真实源 fit_step 产生 θ₂。迟到标签在旧冻结模型上仍能得到合法的 g(θ₁)，但它不会自动变为 g(θ₂)。
本 strict consumer 拒绝把旧版本 proposal 当作当前目标梯度；拒绝发生在优化器/保存之前。
允许的显式 rebase 从新 θ₂ 重放同一份原已承诺 history，保留同一目标证据/body，生成新的 ticket/gradient identity。
重放借用 #8221 的已验证 ReplayFromIndependentStart；旧 pending/taught 对象和旧原件不被改写。
新候选须等于原 Model 从同一 θ₂/m₂/v₂/t₂ 对同一完整 history/target 调用 fit_step 的结果。

隔离的 stale 对照仍调用同一真实优化器，只故意输入 g(θ₁)，并报告新状态及实际目标损失差异。
“使用 stale gradient”本身可定义一个异步算法；本研究不宣称它永远有害，也不把旧梯度叫作非法数学对象。
这里拒绝的是将它默认为新固定 θ₂ 的完整目标梯度。若未来采用显式异步学习，需另列 staleness/步长/信用合同。

## 三个冻结案例的范围

1. Ordinary transition：复用 #8221 实际 full-fit 后的非零 m/v、steps=1。original.fit_step 与 factored.fit_step 对同一两步目标严格逐字一致；trace proposal 经唯一真实尾段产生近似相同候选。clip=0.25 强制走普通裁剪分支。随后各自原始 all-allowed 零梯度调用不改变任何 p/m/v/steps。
2. Delayed feedback：旧 ticket 等待期间执行一次真实 intervening fit。旧版本消费前置拒绝；显式全历史 replay-rebase 再 stage 一个研究候选，对照原始源码的新版本 fit_step。隔离 stale 消费只作预定对照，损失不预设优劣。
3. Moment identity：上述同 p/steps、不同 by[0] m 的反例。完整 transition commitment 互换时拒绝；各自正确 commitment 下均用同一真实 source-derived proposal 产生不同候选，独立核一坐标 Adam 闭式。

复用旧输入/参数不增加独立任务 N。本轮不做新的 FD sweep，不重复固定 θ 或 #8221 边界 campaign。
4个成功候选由同一第二 Python 进程用真实 Model.load 读取并核对完整输出身份；该冷读取不执行 forward/fit。
候选仅创建独立文件，不安装 live checkpoint；母模型对象始终保持原字节。

## 必须保留的原始行为

原 fit_step 的顺序保持：先实际 loss_and_grads；检查 loss/全部梯度有限；检查 lr/clip 有限且正；计算稳定范数；真正全零时直接返回，既不增 step 也不触碰旧 momentum；最后才更新 Adam。
“缺标签 pending”是研究教学接口的策略；原 all-allowed loss 本来合法且产生无信息梯度，不将二者混为一类。
原 fit_step 没有额外的 steps 类型/大小或 m/v dtype 校验。Python int 的加法本身不会整数溢出，但任意外部注入的 NumPy scalar、布尔步数或超大 checkpoint 序列化不是本研究已证明的通用合同。
重构尾段不改变这些原始语义，不顺手添加新门槛。
新 consumer 作为独立研究入口显式限定：纯 Python 非布尔 int steps、0..2⁶³−1；有信号更新还必须留出下一步；完整 float64 p/m/v、有限且 v≥0；总参数≤4096；float 类型的正有限 lr/clip。
这些是新增入口的接纳范围，不被写成原 source 本来就已禁止的输入。拒绝须零新增原 Model 方法调用。
任意极端有限梯度/控制参数仍可能使 Adam 中间值不可表示；新 consumer 检查候选输出，失败不安装母模型，不声称全浮点域优化器稳定。

## 持久化与停止条件

单对象重复 proposal 拒绝；跨进程全局 exactly-once、多文件 crash-atomic commit、可信 owner 和 anti-rollback 尚未实现。
Model.save 用 create-only checkpoint 文件；candidate.json 最后写出。中途失败可留下孤立目录/文件，必须保留并记失败，不能当成功候选。
冷读取只证明本次文件、参数和完整 optimizer 状态可恢复，不证明生产 artifact owner admission。
provenance/history 字段由既定调用者固定，模式及父 ticket 被记录；外部 custody/签名和任务真值不由本模块制造。
所有原件、失败前缀、实际 source 方法 attempted/returned 与 physical optimizer step 增量都保存。任一预设门失败即停止，不放宽容差或重选初值。

