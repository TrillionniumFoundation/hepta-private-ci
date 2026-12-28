# V2 固定公共计划：源冻结与接合合同

## 1. 明确的父源与未执行状态

本候选只准备源码，不修改普通 refs、安装源、52/47/38 工作树或旧实际原件。无 H 请求、Rust 编译、测试、数值参考入口、HIA/native、模型/fit 调用。

准确父层：

| 用途 | 原件 |
|---|---|
| 已审 immutable cohort 五源 | a6e749802129715645b176f4bc8711107b8f60a5，263176 B，e326d727926b748ff2ad0f19a3fadf72a9ecb2b7ae6b52abfb80d92ea1a95ee3 |
| a6e 的薄 lib 注册后原字 | 16405 B，0aa83d3889718ad4b57fc527e9b50da9f93c833443f414d44dcfd39c354144fe；这是提案父，不冒已安装版本 |
| shape47 同账户 getter 父 | episode_work_meter.rs 3513 B，6e5a199cbb5e8c2b2a85acd6240733c06692530c8d0324f1712c1abdae05fe0e |
| 纯数值父 | riccati_common_clock.rs 13244 B，aad63c4d8d4d34137e00e763fe2a308e93b2aa44088a858403a4bf76fb945ac5 |
| 完整数值原算法 | f607 的 riccati_counted_law.rs，10413 B，d9537141ecffabbb867b8e334290ca4c919f9f978b1a878f31c1a4b0a3d515e5 |

数值父的 const Q 起至文件末与 f607 基线逐字相同；区别只是原私有 metered reexport。本增量也只加新子模块声明和 reexport，原 exp40/endpoint/counting/terminal/V1 验证函数不动。

52 正常门的后续真实 postfmt 父源尚不作为本包安装前提。实际接合时必须用最终完整 parent bytes 再机械应用/重基，不能整文件覆盖更新后的 lib.rs/common_clock.rs，也不能宣称本包已通过其正常门。

## 2. 新增与最小父增量

新增七个可读小文件：

- riccati_cohort_numeric_v2.rs：纯 counted sums → 原 Q48 exp/flow；只有 crate-private 调用入口。
- cohort_valuation_v2.rs：不可信输入、固定程序、不可伪造完成 receipt、只读 prefix 类型。
- cohort_valuation_prepare_v2.rs：完整来源/assessor/program/行序接合。
- cohort_valuation_solve_v2.rs：terminal → Done post → 逆 age 等待三阶段。
- cohort_valuation_tests.rs、cohort_valuation_binding_tests.rs、cohort_valuation_rejection_tests.rs：共 27 个 authored tests，未运行。

四个提案父文件只改以下接线：

1. cohort_event_source_v2.rs：子模块/类型 reexport、新错误 variants；旧输入、source、view 字段不变。
2. cohort_episode_v2.rs：State 加保留的 valuation progress；三方法通过原 operation 与同一个 counter；不改原 guard/charge/first-error。
3. riccati_common_clock.rs：注册纯数值子模块与可读 receipt 类型；原算法 body 不变。
4. lib.rs：附加新公开类型导出，不添加依赖、不修改 forbid(unsafe_code)。

SOURCE_DELTA.patch 与 PARENT_EDIT_PLAN.json 对同一 before/after 字节双向复原。parents/ 中原 a6e 五源完整保留；proposal/ 不代表已应用的源。

## 3. 输入与执行顺序

公共调用仅在同一 EpisodeCohortV2 内：

prepare(source) → next_partition()* → prepare_fixed_policy_valuation(plan)
→ evaluate_fixed_policy_valuation() → 只读完整 receipt/progress。

plan.binding 绑定：

- 唯一 source digest；
- source 原 terminal_assessor 与 units；
- 非零 frozen_policy 审计标识；
- waiting_cost=OnlyPublicCompletionFee；其他过程拒绝。

programs 必须按 age 正序、每 age 原 Done 分组顺序，恰一项对应一个完整 key。每项含原完整 key、action、非零 definition、0..9 post duration 和唯一支持的 HeldPreferenceNoNewSignalNoNewFee。definition 是声明的程序身份，不替代真实模型执行或 provenance 验证。action 是该固定完整程序的标签；本版未消费真实 post 菜单，不将非零 program digest 作为动作资格或 owner 授权。

assessment 恰 N 项，完全原行顺序；每项 sample/evidence 都必须相等，其 program 必须为该原行所属公共 key 的程序。gross 由独立 terminal assessor 声明；旧 outcome 绝不送入 terminal_assessment。所有 net 值通过原函数检查 [-4Q,0]，gross 本身不被错误限制为 [-4Q,0]。

不允许 caller 提供 membership、count、child value、detached cohort 或“已经算好”的 continuation。这里没有自由 callback、argmax 或逐隐藏 row 的 action 分派。

## 4. 形状与资源门

沿原 cap：

- N：1..16384；
- public Done program 总数 G：1..1024；
- 完整非空 age 数 K：不超过原 deadline<=11；
- post duration<=9，真实 completion clock+post duration<=deadline；
- 原 retained_source_references<=262144，不清零、不抬帽。

G 是总分组数，强于单 age 的分组 cap。若一个 age 仍有 Still，则将来至少还有一个 Done 分组，因此其 Done+Still 边数仍不超过总 G<=1024。纯 helper 从不把 mass=1 解释为一条经验样本。

源输入构造/解析发生在本模块前，不被冒记为此 counter 已支付。模块内部的新增结构收费：

| 动作 | 预收费 |
|---|---:|
| 估值 prepare/solve 入口 | 每次 1 |
| 重新连接每个原 partition | 128 + 16×current_count |
| 估值 header 与内部 row-program 数组 | 4096 + 8×N |
| 一个完整 public program copy/encoding | 4096 |
| 一个原成员到 program 的映射 | 128 |
| 一条完整 assessment copy/validate/encode | 1024 |
| assessment canonical hash | 实际 canonical 字节数 |
| 原 terminal_assessment 调用及 attempt | 256 |
| Done numeric attempt 初始化 | 512 |
| Done 一条 net 值累加 | 128 |
| 等待 age attempt 初始化 | 512 + 8×current_count |
| Done key/return 接合 | 1024 |
| 一个 waiting edge 留存与加权 | 256 |
| 一个纯 counted transport | 8192 |
| 最终只读 receipt | 256 |

每个费率在对应工作之前进入原 &mut dyn WorkMeter，charge 与 checkpoint 使用原 report 和 private counter。没有 LocalWorkMeter、第二个 counter 或跨 account 报告拼接。未调用 prediction_accounting getter，不依赖 47 的 opt-in 更便宜预测模式。

8192 是显式结构费率，未证明等于机器指令、CPU 时间、HIA 指令数、service fee 或真实 clock。原 account 的绝对 deadline/cancel 总帽继续生效。没有宣称所有最大输入都能在 200m 内完成；预算不足是保留前缀后的真实拒绝。

额外 original-row references：

- row_program 成员映射：N；
- 收到的 assessment 行：N；
- terminal attempt：N。

prepare 在全部 copy 前检查 2N 空间，但只按实际创建递增；solve 每个 terminal attempt 再检查 1。原分区已经占用的 retained 总数继续保留。程序与边记录只引用原分区／program，不另复制原 source rows。

## 5. 失败、unwind 和回执

沿原 operation guard。没有新增外部回调。若原 cancel/deadline/budget 或新语义/算术门失败，first-error 固定、同 account 拒绝后继，不运行 fallback。

这里的 prefix 是 handle 存活时的内存取证；caught unwind 可继续只读检查，不声称进程被杀／OOM 后已有持久日志。

按实际发生顺序保留：

- declared binding，即便 source/assessor/units 不符；
- 已收到 program，包括导致拒绝的原 program；
- 已收到 assessment，包括导致拒绝的原行；
- canonical 的已验证前缀和 validated 计数；
- 每个 terminal 输入，及已返回 net；
- 每个 Done/age 的已累加 sums、完整已返回 arithmetic；
- 原调用计数和完整 source/partition。

数值返回先放进 progress，再 checkpoint；checkpoint 失败不能使已计算的行消失。transport_calls 在最后语义前检通过、进入 helper 前递增。异常未返回时 arithmetic 保持 None。receipt 仅在整条 chain 完成且最终 checkpoint 通过后设置。之后若发生非法重入，旧 receipt 是完成过的取证原件，不能作为新一次采用或 owner 授权。

synthetic()/authority() 固定 true/DENY_ALL。pub struct 的可读数值副本不能转回 source、view、counter、owner capability。公共 input 类型可构造；完成 receipt 和 view 仍不能由 caller 伪造。

## 6. 下一实际门

本包无可派发 H 请求，future execution fields 全为 null。正常候选必须先由 Root 选准确 parent、机械重基与冻结，然后遵守仓库正常门。候选没有 Cargo 依赖变化，不能仅为此附加无关 Bazel 锁更新。

预期正常门至少覆盖原 parent 全部用例和这 27 个新函数；实际 pass/skip 数以日志为准。fix/fmt 的真实差分和所有失败原件必须保留，fmt 后是否允许复测沿 Root 冻结合同，不在本源包预授权。

本包没有给自然模型提供 gross、duration 或 cost 数据，没有证明 Public 声明来自真实外部观测，也未更新 owner/valuation V1、共享 actor、独立输出风险或物理计费。独立 risk 若要扩展，必须沿原 physical law 和独立 failure assessment 加同源字段；不能从 NDU 值或 terminal gross 猜出风险。
