# Generation owner：单条实际握手路径的被动记录候选

## 本块落地了什么

新增 generation_execution_evidence.rs 和八个 Rust 语义用例；在现有 GenerationExecutionSessionV1 内部，四种成功状态转移各追加一条只读事件。new 仍只调用原 solver 一次，plan 不记录事件，begin/observe/stop 的原校验、动作、扣账、版本、horizon 和返回值保持。没有第二个控制 owner、调度器或物理执行器。

当前已完成严格文本重建与完整字节回读；没有 Rust import/AST/编译/用例/H/模型/decoder/Git 写。五 Rust 文本（两新模块及三个原文件的候选文本）不等于可执行资格。Root 需在正常工具链和隔离 checkout 下审核、编译并运行新八项，不能借用已完成的 40 项 Python exporter 资格。

适用的是 research 固定 commit 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655。该提交的 owner/completion/lib 全文 SHA 与此前已审原基线相同。main 不变，分支不变；前轮 candidate_v2 的 capability 文本是独立未合并候选，不能将本 patch 静默套到其不同 SHA 的 materialized 文件。

## 精确新增接口

GenerationExecutionSessionV1::observed_path() 返回 GenerationOwnerObservedPathV1<'_>。视图借用现有 owner；事件字段与视图字段均私有，没有公共插入/替换 API。返回的是原 config、初始 snapshot、完整已记录成功事件、当前 tail/phase、原 caller completion，以及当前有限模型的原 utility 和规范字值 digest。

该 digest 只绑定已经通过原 solver admission 的有限规划模型：原状态与动作顺序、预算/horizon、utility tag/eta 的原 F64 bits、emission、refinement cost/charge、全部概率与后继索引。它不是神经 checkpoint 身份、总体概率认证或 F64 数值误差界。实际 task/validator/session/初始 observation 以原 config 单列，不能把 task digest 重命名为目标/输入产物认证。

| 成功原操作 | 被动事件 | 原状态与来源 |
|---|---|---|
| begin | Begun(实际返回 Decision) | 原 before 与真正 debit/version/horizon 后 snapshot、Await 阶段 |
| observe_refinement | RefinementObserved | 真正通过原支持/版本/digest 校验后改变的 state/observation 与前后 snapshot |
| observe_emission | EmissionObserved(原 Evidence) | 原 session/version/task/validator/nonzero digest 校验后 Sealed 的 snapshot |
| stop | Stopped(原 reason) | 保留已扣 modeled units 与版本，记录 Stopped；不生成 completion |

事件中的内部 state/index 是 owner 内部事实，不自动成为公共可见信息。当前模块也没有认证 caller 提供的 observation digest、validator 或 output 内容。它不会凭一个非零 digest 写 decoder_completed=true。

失败 API 调用没有状态转移，因此不伪造成功事件；原错误原样返回。日志不是全部 API 尝试/错误审计，也不是持久 journal。先前成功 begin 的费用和 pending 状态保持，后续 stop/unknown 原样记录。真实外部失败/部分工作必须由既有执行器的独立 receipt/observer 保留，本块没有把未知 physical work 记为零。

## 明确不产生的证据

missing_complete_policy_evidence() 始终返回八个缺口，即使 phase 已 Sealed：
- 完整冻结 policy/input/target artifact；
- 真实 dispatcher action catalog；
- 经过认证的公共观察投影；
- 完整反事实联合 count law；
- 实际 MAC 与逐路径物理预算；
- 已验证 decoder bundle；
- 绑定 root moment 与数值证据；
- 真实持久 executor receipt。

因此这是 observed owner-handshake producer，不是完整策略列 producer。没有外部事件导入、没有 MAC 数字、没有 decoder 成功布尔、没有未经访问的分支产物，也不生成 exp/log 或 solver coefficient。现有 v3 exporter 的目录/完整历史/同物理律/160-bit/五门边界不改变，当前类型不能被自动当作合格 full-tree 输入。

完整适应性仍要求固定公共投影下跨枝同历史动作一致；新视图只记录一条路径，不声称已核该全树性质。有限模型里存在另一个概率后继，也不意味着它的真实 decoder/cost/reward 已被观察。

## 有界新增工作

模型投影只在原 solve 已校验 states<=256、每状态 actions<=8、每动作 outcomes<=16 后执行。最大规范序列化长度为 256*(14+8*(13+16*12))+64=423488 B；一次 Vec 请求容量 512 KiB，不需要扩容。每个成功 new 恰一个模型 digest；失败 new 尝试最多一个，原 invalid model 在此之前拒绝。没有新增浮点求值，只保存原 bits。

记录成功转移最多 66 条：初始 horizon<=32；每个 Refine begin 消耗一步且只能跟一次 observe/stop；Emit 或 stop 终止；pending 时 begin 拒绝。log 预分配 66 个 Event。这个上界来自固定私有 owner 的不可变转移规则，record 没有公共入口；不以样本数量代替证明。每次 append 与 observed_path getter 为固定额外工作，事件 payload 保留原对象，不改 modeled costs。

新增 hash、临时内存及记录 CPU 不能称为免费或物理 MAC；它们是新的宿主额外工作。未来真实执行性能/计费必须单列，不能用原预算单位推断真实费用。当前没有测量 wall/CPU 或声称提升速度。

## 重建与构建接线

PATCH_MAP.json 绑定三个原文件的完整 SHA/Git blob 与对应候选 SHA。OWNER_EVENT_HOOKS.patch 共十个 hunk，56 增、1 删；被替代的一行只是原 solver 调用移入同次局部变量。两个新模块原样复制到声明目标，目标须原先不存在。所有 changed file 必须零 fuzz、零跳 hunk，并全文核候选 SHA。

本地 materialized_v1 的三个文件只是便于全字节审查；公开提交只需 patch、两个新源和来源映射，不必重复提交三个完整原文件。禁止修改原 frozen checkout 或自动对当前 branch 应用补丁。

原 Cargo.toml 已依赖 codex-hepta-types；本块不增加依赖或 Cargo/BUILD 修改。crate 的 BUILD 使用 codex_rust_crate 默认 src/**/*.rs，宏接口和 lib_srcs 已只读确认；两个新文件通过显式 #[path] 模块与 public reexports 接入。没有验证整套 Bazel 宏、工具链或 build 是否成功，Root 最终实际编译仍是独立门。

## 八个必要语义用例

CASE_PLAN.json 固定八个测试：readonly plan 无事件；begin 返回与 after 一致；两次 refine+emit 的六条链；错误 API 不冒成功且费用不抹零；indeterminate stop；模型 +0/-0 bits 与 context 分开；最大 32 refinements 的 66 条；已观察一支不充全反事实支持。

这些用例调用真正新 Session 方法与字段访问器，不模拟另一个 owner。只使用合成有限 ExpectedValue 模型，不运行神经 backend、decoder 或 MAC observer。完整成功预期共十个 new、十次 model projection、82 条成功转移；这些是源码计划数字，尚不是实际计数。

Root 可在已批准隔离树上使用 CASE_PLAN 的限定 Rust test filter 和单线程；实际 compiler/checkout pin、编译结果与 H 请求尚未绑定，execution_ready=false。不安装依赖、不运行旧全仓测试、不借 Python 40/40 代替新 Rust 八项。

## 后续真实接线边界

这一步使记录来源来自 owner 成功方法内部，消除了需要手工重建这些 before/after/Decision 的问题。下一步必须从正常 physical dispatcher 接唯一 call receipts、真实 MAC observer 与 decoder validator，再由固定 catalog 将本日志转换成 v3 的单路径证据。只有独立完整反事实来源也齐备后才允许组装完整策略列；缺项保持 Unsupported/Incomplete。本文没有安排或执行那些额外物理调用。
