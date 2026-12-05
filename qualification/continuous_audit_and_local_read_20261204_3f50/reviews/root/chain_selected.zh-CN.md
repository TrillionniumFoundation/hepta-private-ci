# Root：Chain 独立 LocalRead selected consumer

结论：**源码增量接受；没有发现确定静态阻断。新 profile 的原生格式、编译、测试与实际 CLI 资格仍为 NOT_RUN。**

审查 manifest `24142a03c277a1a1a6e8585a9496a415916ba5a3c742ed322efbe619898724fa`，patch `241d74fecc1bc843420ae7881fd8d079a2fe827f189ba858347a0a743e8450e3`。Root 全文读五个新增体、两项测试、原共享 codec/selected 完整体和六个旧路径增量，并与 Hepta 完整 LocalRead codec 对照。

独立核验原 commit `1966d20f49ba03bec19faa52c93a76f590f9de96` 和十个完整 Git tree 对象，逐路径确认六个 before 的原 blob 与五条新路径在同树缺席。所有 after 与完整 37,484 B patch 重构匹配，560+/18−。首个 root 数据脚本误把已有 Git header 的 `.raw` 当成不含 header 的 body，重复加 header 导致 hash 断言失败；原脚本及失败已保留。修正仅解读已有对象表示，并额外核对完整 header/size/SHA1，未修改源或重跑项目。

## 独立语义与原 owner

新 `observe-selected-q24-local-read` 是明确的 CLI 分支，进入独立 loader family/tokenizer/profile。新 binding 只接受原 64 维 one-hot18、三条固定有序动作及原 schema/encoder digest。相同 64 维不会使 Ordered 许可或绑定转换成 LocalRead。

公共数值 API 仍要求原实际 `CellAdoptionUseV1`、只读 cache、确切 selected snapshot 和当前 execution boundary，并在 `with_selected_manifest_guard` 内重新读取真正的 selected manifest。调用者提供的期望文件不能替换实际已选数据。

新增输入是纯数据：最多 8192 B compact canonical JSON、4096 B returned_view，明确全 i32 exit，重复/未知字段与缺失 null 字段由 decode 和逐字重编码拒绝。初始两类和 Observed 十六类的状态约束、class 公式与 Hepta 一致。Root 独立逐字比较 PROFILE、INSTRUCTION、RECIPE 和 canonical-contract 字符串；width 与 byte bounds 相同。returned_view 的原文摘要被保留，但它不进入 64 坐标或分数。不同文本具有同一类别时，数值输入与特征摘要仍相同。

这不验证实际 exec、previous step 或 teacher；CLI 把 host attestation、输入历史、训练历史、任务效用和外部动作执行全部标为 false。数值函数没有自动 argmax/action dispatch、Replay、ModelUpdate 或奖励调用。

## 原检查没有放宽

原 Ordered 的 head decode 仅提取为 private 公共函数；Root 将三个新参数替换回原 binding 字段后，整个原函数体逐字还原。semantic digest、evaluate、bounded deserializers 的完整后缀逐字相等。LocalRead 使用同一 64×5 head 编码、原参数范围、checked i128 乘加、trunc0、完整 action/value/uncertainty 输出边界与 abstention 规则。

原 Ordered 观察/consume 前缀逐字不变。新的 private closed enum 只选择两个固定 family，不接受 caller 字符串。原模型与环境 manifests 的完整 byte/chunk 预算、原 protected binding/head 映射、全部实际 cache manifest 比对、完整 cache loop 和原 verified writer 读取 helper 逐字保留。候选/环境额外文件不能靠只检查两个主文件绕过完整验证。

deadline 仍是原合作式检查，不能强行中断同步 SQLite 或文件系统调用。新的 wrapper 不把它表述为硬实时完成或永不阻塞。原低层 numeric digest/format 并不授予外部操作能力。

## 两个测试定义

新测试使用 synthetic head/环境，但真正建立原 TCA1 owner 与 TCL4 cache，并经过原 observe/adopt 接口。它覆盖两个 family 相互拒绝、observe 不等于 selected、只读 cache 强制、当前 execution/snapshot、完整 byte 预算、实际 owner 冷开同摘要、同类不同文本及过期 selected 拒绝。另一个测试检查 canonical 输入污染、重复字段/非法 exit/mask/instruction、正确保留 value/uncertainty、输出越界与负 uncertainty 拒绝。

这些是实际 owner/consumer 的测试定义，不是 Hepta 拟合模型的跨仓库实验；运行结果尚不存在。Hepta HQLX0001 的 candidate decoder、原 parent 完整比对、prepare 与输出协议在下一独立层实现。当前层不修改奖励、共识、NoGain、采用决策或 production issuer。
