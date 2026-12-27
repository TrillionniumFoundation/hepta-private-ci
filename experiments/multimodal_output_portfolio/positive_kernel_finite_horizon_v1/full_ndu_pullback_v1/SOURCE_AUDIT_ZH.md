# 原MM4训练与新完整pullback的源码差距

## 固定范围

原源根为已发布 recovery_source_v2r2/source，SOURCE_MANIFEST SHA256为128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0。其80成员及清单本身共81原件只读核身份；这不是宣称本轮逐行重新审过全部80源。SOURCE_PINS单列实际阅读的模块/片段，VECTOR_DEPENDENCY_MANIFEST绑定完整未来依赖。旧源、输入、费用、目标、模型、Git均未改。

## 1. 原训练为何不是生成器的完整NDU梯度

原 research/mm4_training.py build先核真实生成封口/一次目标释放，shared从root和对应模态两个paid state取样，Direct只用root。文本采用alignment后标签CE，数值采用raw Huber；shared另用paid正负gross有限对比驱动modal_drive，并对baseline保存hard action payoff只反传critic路由参数。源码返回明确写actual_global_generator_VJP=0、native_VJP=0和unused_readout_mask_budget_bars_not_propagated=true。

这不是旧实现声称通过后被推翻；它本来就声明有限代理/提案范围。新的缺口是把一个明确可微terminal与真实递归目标连接，而不是给旧hard评分补一个未经定义的导数。

|原片|新源中补的路径|仍须另行验证|
|---|---|---|
|固定payoff critic PB|同一context/action CE同时给value和log-policy bar|固定π误差界不等于π(Q)耦合图界|
|没有native反向|每行四fresh C0 factor各反向一次|不得消费旧保存factor/handle|
|只用critic weight/bias|feature bar进入共享root readout|mask/budget ambient bar不是离散梯度|
|drive finite contrast|paid actuator、16tick物理、held drive、encoded全链|硬对比信号不等于该连续导数|
|生成头代理方向|声明terminal的四output bars、previous-output carry、raw head及残差|hard codec/质量不因此光滑|
|固定初值/input|每行汇总state后initial一次、input一次，direct与encoded相加|foundation模型反向仍未接|

## 2. 原生、费用和真实身份

ModalNativeAdapter.pullback的full_state已经包含固定ψ对rho/kappa/A的链。新模块只加full_state；coefficient_derivatives仅保全诊断，不再第二次加state。概率p同时进入raw权重和standardized increments，两项均保留。原finite-law VJP/driver源码和协议均按SOURCE_PINS只读。

费用沿原位置：terminal在child前扣；current在C0逆后扣；dynamic再扣；critic在action CE后扣；context聚合各完整row。当前price和visible_count固定，因此conditional反向对这类离散输入不作训练。新返回仍保全各位置fee bars，而不把它们塞进1/D缩放。

新live入口逐帧先validate，再检查8paid的input/initial身份、encoded字、trace.initial、真实held drive、action/sign/key及previous-output链与同一root/common一致。各帧单独合法不足以证明它们属于同一次前向。此检查不替代未来正常进程、完整原件、owner/source/terminal来源准入。

## 3. 可直接用于下一实现的局部入口

新 mm4_training_port.build_conditional可在独立study中替换shared的原surrogate/contrast/partial-routing段：调用新的live forward/pullback，保存完整34块bar，再映射到原11块proposal布局，使用原normalize与step=1/16，产生新的simultaneous owner。原23块在此提案保持固定；这不是更新845542词的完整优化器。

必须由新caller提供fresh native session、真实生成tapes、固定terminal provider/identity、真实durable recorder和独立proposal source SHA。该入口无新目标/codec，不能拿同一terminal定义在每个FD端点重新拟合。block归一化和盒投影是优化器，不是梯度恒等式。

Direct须独立优化同容量模块、同terminal与信息预算；其root-only static目标不包含没发生的动态C0或费用。此包不伪称完整Direct的新执行profile已实现，也不自动adopt新owner。硬输出与硬评分的最终共同验证仍必要。

## 4. 当前资格到底覆盖什么

固定纯10组验证9条C0输入、真实raw权、增量双链、raw/normalized CE、共享value/logit、嵌套DAG、费用位置、有符号seed与pooling解析式。调用方同一参数的多条边均求和；α=η与α>η是刻意不同的测试。它不导入新向量代码、NumPy或旧模型，不是当前MM4全向量/native/encoder训练资格。

两份原严格前向源码逐字继承，但新调用、反向、interval组合、harness仍须根首次实际验证。源码/AST通过、同行静读、历史前向成功分别记账，不能互相追认。
