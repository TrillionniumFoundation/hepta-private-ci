# 纯混合权重编辑的精确状态迁移

## 实现依据

当前 leased Stem 把混合权重与动力学权重一起计入 core_id；混合权重变化会被普通 continue_with_active 拒绝，完整 replay_with_active 则重新计算全部输入前缀。实际 step 中 memory_weights 只出现在 features 的读出计算中，不参与边界、ready、指数模态、receipt 或时钟的更新。

本改动保留原模型身份、保存格式、普通续行与完整重放规则，另增加显式的纯观测剖面迁移入口。它处理混合权重及读出编辑，拒绝速率或动力学权重变化。

推导对应 model.py Git blob `c3feaf2f06fb22f424b668a4c3076c7284ff2ba9`，owner.py 前像为 `23521494a0b0d7f91e14c260c6d25ab62e790140`。原 runtime_id 的五个源码输入不变；新 transport 与 Owner 接线另行绑定和验证。

记完整数值状态为 s=(b,a,Q,r,j,c,t)：各层边界/ready、四通道指数模态、receipt 及其游标、事件游标和物理时刻。原始 step 先计算

\[
 h_{i+1}=h_i+R_i(b_i',a_i',x),\qquad
 Q'=e^{-\nu\Delta t}Q+(1-e^{-\nu\Delta t})U(b'),
\]

随后才构造观测特征与读出

\[
 \phi_{\pi}(s',x)=[h,\ 2(Q'\pi-\tfrac12),\ r',\mathbf 1_{\mathrm{unknown}},\ 1],
 \qquad y=W\phi_{\pi}.
\]

pi 与 W 不出现在潜状态更新算子中。若将来将读出反馈到状态，本结论需要重新建立。

## 命题与证明

父、子必须是当前精确 Stem 类型，具有相同的 config_json、encoder、backend、runtime、exact_receipt 和 contract。所有 core 参数的名称、形状、dtype 与字节相同，rates 的形状、dtype 与字节也相同。两者分别满足原 Stem 的完整参数验证。

令 T 将已由父验证的完整 State 复制，只把 core_id 改为子 core_id。数组使用原 immutable 构造复制为不可写的私有字节。子模型再验证 T(s)。

对于共同输入和物理时间增量，父子执行相同的投影、归一化、逐层 preactivation、仿射更新、指数记忆更新、receipt 和游标更新。参数和操作数逐字相同，在同一已绑定算术运行时及同一原生核下产生相同的数值状态；core_id 是各自的身份标签。按共同输入序列归纳，每一步成功返回时全部状态数值逐字相同，T 与潜状态更新交换。

pi 和 W 的差异会改变特征与输出。本命题不声称不同读出具有相同的有限输出域，也不把两套闭环策略产生的不同未来输入视为同一输入序列。迁移没有执行 step，之后仍执行原有输入、后端、状态和输出检查；本轮有限资格先针对 NumPy 后端，不提前转授原生核资格。

对于含旧前缀的真实 Owner 状态，迁移结果等于子模型从相同初态重放同一完整前缀的潜状态。初始数值状态只依赖相同配置、速率数量和 receipt 规则，原前缀又由相同更新逐步产生。这个结论不重用父模型的旧输出。

## 原子发布与代际关系

新增 continue_mixture_with_active 使用既有 BEGIN IMMEDIATE 事务，读取完整源会话、active 版本及 caller 指定的 expected_epoch。陈旧 epoch、已关闭源、撤销模型、损坏 payload、非法状态或任何动力学差异均拒绝。

迁移成功仍由原 _create_session 插入一个新 lease；parent_session 指向源会话，start_cursor 固定在源前沿，旧源会话与事件不变。事务失败按原规则回滚。新会话后续事件沿用原 step 和去重表；完整重放仍通过原 _timeline 读取已固定祖先前缀。

adopt 的独立损失及保留约束完全不变。本入口只给已成为 active 的模型分配新 lease，不发布模型、不授予动作权限、不代替跨进程 Workflow 恢复。

## 验证与成本

比较和复制成本与参数及状态大小成正比；迁移使用 0 次模型前向，避免对长度 T 的前缀执行 T 次 step。核心字节比较有真实成本，不能写成零成本，也不能从此推断设备能耗或整体任务速度。

独立面板将覆盖：真实输入历史的迁移与完整子重放逐状态相同；源继续、分裂后的祖先前缀及新会话去重；关库重开；不相容 core/rates/encoder/runtime/receipt/contract 与陈旧 epoch 拒绝；插入失败的原子回滚。实际 forward 数量预先固定，保留首次执行原件。此文件先登记源码和推导，不提前填写验证通过。
