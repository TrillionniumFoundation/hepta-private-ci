# Circuit heldout recovery-v2 / test-v3：根代理独立源码审查

本审查针对灾后新实现，不继承旧 eacdf… 草稿或其已丢失的源码身份。代码作者为 chain_audit；根代理逐段读取新 types、core、全部八项 test-v3 及相应原 Cell/SharedEncoder 边界。这里只读静态审查，尚未据此宣称 Rust 编译或 native 通过。

## 固定审查范围

- core：61139ead8229d8bed0545b6f6266e913a6abbe27b9ab261ede09496c9827d69e。
- types：8bd78ac52006341242f3eb20f6154dbc6a240a0ae7ea3f36fc19f2613589d209。
- test-v3：2f5cba1b7d1f7915e9fc921356afbe1d8fe289d2b0a16f33106d134432f8a30b。
- 旧 7b43 的 lib 全文不可覆盖 61361；只能把新增 mod 与 exports 逻辑合入。native prepare 应验证其完整父 tree 为 56200b8084bbf7c3db77c147102a39553fc69ccb，并单独记录合并后的 lib SHA。
- 预期 native 初始输入 tree：2c35b7f1570fb8e499d67f7c0ff458132a2594ff，由资格 owner 核验；格式化后的树另记。

## 结论与执行条件

没有发现阻断级 P0/P1 逻辑问题，也没有据静态检查确认一个必然的 API/borrow 编译错误。可以进入有界的初始 fmt/scoped fix/ready fmt 与新的 native gate。此结论不替代编译；任何实际编译修复须留原失败和精确新源码 delta，不能引用旧草稿资格。

资格范围应是原 edge/selection/objective 与八项 heldout，总计预先枚举的 21 项，JUnit 名称需完整核对。它不改变共享存储 core，不需要为了计数重复所有无关包。最终 fix/fmt 之后不得再重测，最终源必须与通过时相同。

## 核到的具体性质

1. 所有借用数据先有硬形状/数量/范围检查：四份 artifact 长度上限，1..256 evaluation rows，1..512 exclusions，row id 唯一、source 非零、完整 action+value 目标范围、原 shared input 验证。late row 无效也在任何 factory 前拒绝。
2. 冷 artifact 实际解码，候选保持同一 Cell 与 action width，parent+1 generation，固定 uncertainty/bias/threshold；ReLU 增加的 uncertainty 系数必须零。实际 edge constructor 的 encoder/output ABI 必须与候选头相符，换 upstream artifact 不能悄然复用旧下游身份。
3. 全部目标/行序/source/input/四原件/排除表/评估 scope/action 语义参与 binding。排除条件为 row ID 或输入 digest 相同，明确覆盖声明的 training 与 optimization retention。
4. 通过全局 preflight 之后，三种 path 均创建独立 owner 并实际执行冷头，某个 factory/backend/row 失败不丢弃其他 path 或 row slot；后续行继续，abstain 保留完整原 output。任何失败/abstain 都不给完整 metrics。
5. 三路径完整运行后比较实际 base feature prefix digest，不能只以相同 encoder 标签认作同一特征；NoChange 和两条新 path 的原 base generation 关系保持显式。
6. request ID 包含完整输入 binding、path 与 index，并真正传入 backend。第八项用十二个实际 Driver requests 对应 observation，核同 path/跨 scope 不复用 ID。它是请求区分，不是远端物理执行证据。
7. 指标包含每个 action logit 和 value，argmax tie 取第一个。最大差值为 2B，256 行、至多16 action 的 SSE 仍远小于 u128 上界。test-v3 补上非零 value SSE 与非赢家 action target SSE，避免仅比较 binding 而漏掉指标分量。
8. 原父/直接/ReLU 数值 fixture 经过真实 select_cell_edge 的 ridge 产生冷 artifact；三个独立 golden 预测和 MAC 上界具有鉴别力。它不是直接伪造一个“fit成功” receipt。

## 必须继续保留的范围限制

- Run 为私有构造的描述性对象且 DENY_ALL，无签名、选择、采用、grant、支付能力。
- 输入 labels、source digest、action 语义与完整 exclusion union 仍是宿主声明；数值层不能发现被隐藏的训练暴露，也不能证明独立用户、真实需求或秘密 holdout。
- 重复输入而不同 row ID 会作为多行计量；rows 不是独立样本数的统计认证。
- 完整保留三 path/row 的保证从成功的全局 preflight 开始；preflight 拒绝直接返回 Err。宿主若核算全尝试成本，必须自行保留这一段的输入/拒绝和成本，不能只消费返回 Run。
- factory/driver 仍是可信集成边界，接口收到请求并不证明远端物理执行。elapsed 是嵌套 wall 区间，不可简单求和成 CPU；full-shape MAC 是上界/尝试计数，不是 FLOPs/RSS/完整训练费用。
- 本 profile 为 action+value 的离线数值比较；不能自动借用另一个 action-only ModelUpdate profile 的训练许可，也不证明跨 source 训练权限已接通。
- 独立 API 的成功不证明整个服务已经接入该评估器；adoption、真实用户资料、当前原权限以及 Chain 有用工作消费还需另外闭合。

据此允许按既定1CPU/4GiB范围推进新的原生资格，不启动长时模型作业或外部教师调用。
