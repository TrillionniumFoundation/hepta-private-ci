# 覆盖 3072 个权重元素的正式新 cohort 合同设计

## 状态与目标

这是源码级设计，尚未实现、注册、安装或调用。现有 single patch 与 cohort 的 1024 元素合同及所有历史 release 保持原样。目标是让同一 safetensors 工件中一个或多个张量的 **合计最多 3072 个元素** 成为一个明确的新版本事务，统一验证、统一预算、一次不可变发布，并能按该事务的完整逆补丁恢复。

设计优先复用原生 Rust artifact store 的描述符读取、全文件身份、私有目录、同 owner 锁、禁止覆盖发布与 manifest 校验。HIA 负责可验证的编辑方案及数学 gate；Rust Runtime 负责真正的工件拥有权和文件事务。不能把 HIA 代码 slot 的 adopt 直接当成模型参数 owner。设计所据固定源码和版本见 SOURCE_SUPPORT_MATRIX_ZH.md 及 primary/ 中的原件。

## 1. 新入口与旧合同隔离

建议单独注册 weight_cohort_patch_v2 与 weight_cohort_restore_v2；固定 profile 为 f32-cohort-3072-v1，不接受调用者任意给出 max_edits。源中旧 MAX_EDITS=1024 和旧 schema、旧 ID domain、旧存储 manifest 验证继续有效；新模块、schema、profile、ID domain、manifest 与 source identity 均版本化。

新请求至少绑定：完整 parent SHA；张量目录身份及精确名字/dtype/shape；每个 index 的 before/after 原字；data/selection SHA；全局目标与 NDU/约束版本 SHA；数学与机器执行 profile；当前允许的训练/优化器策略；代码及依赖闭包；请求者/owner 身份；各成员及全体的预算。必须将这些字段一并包含在不可变 intent 的身份里，而不是事后附加元数据。

若另需真实模型指针发布，应另设 owner generation/expected-current 协议，不能隐含在“工件已生成”中。第一版扩展仍只提供隔离不可变工件。

## 2. 全量 admission 与一次事务

新验证器计算所有成员的总 edits，要求 1≤n≤3072，成员至多 32 个；重复张量名和重复 index 拒绝。一个 A[4,768] 张量的 3072 个词放在一个 member 中。内部可以分批遍历以限制工作缓冲，但所有批次必须属于同一 intent、同一父描述符、同一计数器、同一精确全局预算与同一个未发布 staging 目录。

不允许三个公开 patch 调用、不允许同名张量拆成多个 member、不允许每批重新从零计算预算。任何成员或字节 admission 失败，都在完整候选对外可见前停止。持锁和 effect owner 的生命周期覆盖完整验证、写入、目录发布、读回与 outcome 保存，不能在响应取消时提前把 effect fence 释放掉。

对 source size、header size、每个 tensor extent、累计 edits、请求字节数、manifest 序列化大小和总 store 增量都必须做 checked 算术。保留旧 2 GiB 模型 / 8 GiB store / 目录数限制，不因新元素数自动加大总存储权限。新 manifest 上限须由最坏名称、索引、字段长度推导，再精确检查；例如可单独提出 1 MiB 新 profile 上限，不能假定旧 512 KiB 对所有 3072 请求仍足够。

## 3. exact F32 预算核心

旧 weight_norm.rs 把有限 F32 写成整数乘 2^-149；该整数绝对值小于 2^277，两值之差绝对值小于 2^278。因此单项平方小于 2^556。对于不超过 3072 项：

sum d_i² < 3072 · 2^556 < 2^568。

现有九个 u64 limb 共 576 位在宽度上仍足够，但旧函数的 **1024 项检查不能绕过**。应增加一个 source-bound 的新函数/固定 profile，显式计数至 3072，并完整保留每次加法/乘法溢出拒绝。旧调用仍进入旧 1024 核心。F64 半径应继续按其实际存储 bits 精确分解后平方比较，不能先做舍入的浮点 radius*radius。

第一版仅允许 F32；若扩到 F16/BF16，可沿现有精确提升到 F32 的路径另绑定资格。F64 元素的指数范围不同，不能沿用这个 F32 宽度论证。固定源码虽已有 F64 单 patch，不能由此认定 F64 cohort norm 已成立。

此预算是被编辑存储参数的 L2。LoRA 因子 A 的 norm 不等于有效层 BA 的 norm，更不等于全模型或 NDU 价值代价。若策略限制的是有效层变化，必须另绑定对应 B、dtype/scale/实际执行映射，并对有效编辑的所需范围给独立证据。已有全目标范数下界可先让 planner 拒绝不可行提案，不必先写入候选。

## 4. 发布与恢复的原子边界

正常流程为：源与全量 admission → immutable intent → 一个 staging 目录中写完整 candidate 和包含全部 edits 的 reverse manifest → 文件 fsync → 目录 fsync → 禁止覆盖的目录 rename → store fsync → 完整内容读回 → 独立 outcome。

对外只有一个完整 candidate 目录，内部第 1/2/3 批均不得作为独立工件发布。native restore v2 必须重新验证该完整 candidate 与 manifest，再用所有 3072 个逆词生成一个新工件；其完整 SHA 必须等于原 parent。恢复不会覆写 source 或 candidate，因此这是不可变工件恢复，不是把运行服务当前模型指针切回去。

若响应丢失，应保留原身份，用正式只读 status/reconcile 接口确认已有 intent/outcome 和工件。禁止另造事务身份重放。不把“客户端连接断开”“stdout 空”“当前未观察到目录”当作未执行证明。必要的清理/退休另走正式有来源的接口，不绕 owner fence。

## 5. HIA 与 Agent 的连接

建议 HIA 输出一个类型化 WeightEditPlan：张量图/依赖闭包、合法编辑集合、目标与误差界、全可达状态覆盖假设、NDU/quality 证据绑定及有限预算。Agent 的解释和优化方案只是 proposal；Runtime 验证 source/profile/budget 字段后才允许进入工件事务。

State、First-Passage/Reset、Call/Put、Belief、Continuation Q 与 NDU 的语义缺陷定位需要各自的反事实、干预和端到端质量证据。仅知道参数图中的节点存在，不能推出该节点是收益瓶颈。固定特征凸问题、rank 可行性、精确范数下界和量化误差可用来提前排除无解或越界目标；这些 gate 与原生字节写入各自绑定，不相互冒充。

生产 adoption 至少还需：真实 parent/model-owner generation；机器布局和数值 profile；所有相关状态/optimizer/reset 策略；相同评价样本与对照；质量均值和风险 gate；完整 NDU 价值控制。旧 rank2 与新 rank4 的数学等价不保证原机器执行逐字等价。该问题不能靠工件事务成功来消除。

## 6. 最小资格与交付界线

实现后只做能回答新增风险的有限资格：合法 3072 单 member 全量计数与精确范数；3073 拒绝；跨成员总量超限拒绝；重复 tensor/index 拒绝；源/hash/before 绑定拒绝；真实正常发布一次及完整逆工件一次；旧 1024 API 保留原界。不得为了显示覆盖而重做已验证的 HIA graph 412 例，也不进行故障/崩溃注入。

正常 roundtrip 的通过只支持正常路径及该固定来源；不能泛称取消、断电、timeout 或任意并发恢复已获得资格。若需要那类保证，应先明确模型、正式 status API、可审日志与来源，而不是从一次正常调用外推。

现阶段交付物是本设计与合法 1024 子集的具体请求。没有修改现有上限，没有部署新 cohort API，也没有声称完整 3072 候选已经被原生事务承载或达到质量提升。
