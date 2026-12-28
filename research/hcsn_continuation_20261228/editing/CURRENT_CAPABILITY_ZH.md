# 当前事件基座、直接赋权和编辑接口

固定审查起点：`a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。
本报告核对相关架构、源码和既有证据，不冒称再次逐行审计全仓。

## 当前能力按架构和证据区分

共享事件基座当前以两状态、输入条件化 renewal HCSNStem 为对象。旧三状态
MovingImplicit、四维数值参数场、paired-renewal 分支和当前直接赋权事件 stem
不是同一个模型，容量、训练与稳定性证据不能互换。来源：
[ARCHITECTURE](../../hcsn_foundation_20261227/ARCHITECTURE.md)、
[BRANCH_FOLLOWUP](../../hcsn_foundation_20261227/BRANCH_FOLLOWUP.md)、
[直接赋权设计](../../hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md)。

| 能力 | 已有证据 | 不能由此推出 |
|---|---|---|
| 实际物化 | 三档所有密集参数被赋值并被消费者使用 | 同量级独立知识或有效语义容量 |
| 明确规则赋权 | DCT 基底、预定尺度、偏置与七组数值探针，不用模型前向构造 | 助手一般知识已进入这些权重 |
| 连续状态 | 每层每通道 `(b, ready)` 及仿射递推 | 任意长期事实记忆与选择性检索 |
| 有限键编辑 | ACT 头真实变化，保护声明的旧键，F32 后重验 | 任意旧任务保持、主体表示改善、无限编辑容量 |
| 本地状态续算 | 未编辑 0.1B、三个 CPU 进程、3+4 事件字节一致 | 编辑后续算、跨 profile 迁移、生产 owner 权限 |
| HIA | 局部算子、实际调用及有界近似证据 | 完整密集主体、特殊函数、训练后端全部实现 |

当前直接事件模型参数数是 100,824,092 / 503,687,196 / 996,692,508。
这些是实存密集系数；初始化仍来自小程序。第一层 32 维输入子空间、完整矩阵
可编辑自由度、已获得知识量应分别报告。七个家族名只声明接口，不能自动赋予
感知、记忆或自我改进能力。详见
[独立功能审查](../../hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md)。

## 对旧 blocker 的更新

[旧清单](../../hcsn_audit_20261227/BLOCKERS.json) 的六参数、固定头、单 cell
前向敏感度和 Pareto 更新已完成其有限条件验证，不再包装成新突破。这些更新
有导数；`0 VJP` 不等于无梯度。事件分支虽已有主体、latent、typed 端口和
真实任务，仍需区分主体收益与读出、目标重写、初始化的影响。旧 persistence
优势、任务退化、约束方向不足和较差耗时全部保留。

| 旧缺口 | 当前进展 | 仍开放的范围 |
|---|---|---|
| 深层时序信用 | 事件主体可微；线性工作量扫描给完整一阶反向 | 有用共享表示、长时域泛化、同预算任务优势 |
| 多模态与总时间 | 多分支真实任务与当前主体执行接口 | 当前直接事件主体的广泛多模态和规模优势 |
| 持久编辑发布 | checkpoint、head patch、未编辑 snapshot 已齐 | 分布式 owner/fencing、真实路由、主体迁移 |
| 全局 NDU | 明确局部目标、数值控制实验 | 任意局部改动保证全局效用改善 |
| 全 HIA 后端 | 局部核、原件、误差和成本 | 密集主体与完整训练路径 |

Cell 还要求观测来源、encoder/preprocess/projection 身份、独立状态 owner、
generation 和数值 profile。MemoryRead 需要可寻址、可撤销、有来源的长期
记忆，不能只依赖收缩的浮点状态。来源：
[CELL_REQUIREMENTS](../../hcsn_foundation_20261227/CELL_REQUIREMENTS.md)。

## 本轮选择的实际接口缺口

既有 [本地会话验收](../../hcsn_foundation_20261227/direct_stem/local_session_v1/README.md)
显式限定 `head_edit=None`、generation 7，尚无编辑后 head 的成功续算。
本轮补“同主体、同来源、同 profile 的单次显式 head 编辑，在原状态和游标上
采用下一 generation，再由新进程加载续用”。这不是再做一个 head-only HAR
统计，也不是语义能力证明。

实现重用 loader、有限锚点解和 snapshot；以实际 body 哈希、隔离候选、状态/
游标比较及不可覆盖采用标记连接它们。见
[新模块](../../../tools/hcsn/editing_continuation_20261228/README.md)。
范围是一研究会话的一次 base-to-head 迁移。全 body 重读校验被计费，不是
常数成本或完整生产发布协议。

## 当前主体的真实任务建议

subject-disjoint HAR 对当前事件主体仍能回答有用的有限问题：在相同输入、
池化、标签、优化预算及近似参数预算下，完整主体学习是否优于直接赋权后冻结
主体的闭式读出。应保留同构随机初始化，GRU/Transformer/LIF 与简单时序
基线的合理训练方式，并比较完整质量和费用，不能只比较扫描核。

主体与头部参数变化及效应须分开报告。未参与训练的 subject 用于评价；最终
测试集不能成为每次编辑的接受门。新任务主体编辑还须在独立旧任务/旧 subject
回放上记录退化。这仍是传感器任务，不是全模态 foundation 证明。本轮真实
任务由主线程负责，编辑子线程不另启动大型训练。
