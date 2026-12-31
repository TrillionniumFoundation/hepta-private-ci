# Native Owner Event V1：一次有限软件资格协议

## 1. 资格对象和来源

当前是未执行候选。执行仅允许根审阅固定 RUN_PLAN 和全部源码后按 fixture → qualify → verify 各一次；任一阶段失败或副作用未知即保存并停止，不改门、不自动重派。

普通 Owner 固定来源 `TrillionniumFoundation/hepta-private-ci@ce74c9f0c8a7d09748f91271f39b8fe4f5457853`，原 Owner/model 及其 14 个 runtime 源文件逐字节保留。新主分支 `305348a50f1679a5c3e1c618a7143ae3824d9773` 的同 14 个 runtime 文件加 task.py/test_owner.py/原 NPZ 共17件已与旧全文核为同 Git blob 和大小；这是来源身份核对，不是新 head 运行结果。

新增独立 `native_owner_event_v1/native_event.py`。`NativeEventOwner` 继承原 Owner，原 `step`、model、runtime_id 不改。显式新入口 `step_event` 使用严格不可变 `Numeric32Event`，返回独立 `NativeEventReceipt`。它在同一 SQLite 事务执行一次原 Stem.step，原 events/session 更新和新增 native_events_v1 记录一起提交。额外记录绑定完整输入、原输出、71维原生特征、前后完整状态和原租约/来源。它不接收或执行旧 2×28 历史 readout，不构造 fast/slow、Bayes 或 gate。

`width+7` 是 hidden +4 theta +receipt+unknown_receipt+bias；原 readout 是七类各四输出的 `(28,width+7)`。本夹具 width=64，所以原生特征为71维，输出为28维。边界/ready 的每次流转使用模型内部 dt；调用者 elapsed 作用于物理时间和 theta memory。即便 elapsed=0，普通 Stem 仍可推进 boundary/ready 和 cursor；不得把它当无事件。

新入口每次冷核当前 payload 与模型身份，保留原关闭/撤销/旧 lease 语义，不修改旧 cache。重复事件先做来源/租约检查，再返回既存 matching native receipt，0 forward。旧 Owner 事件若没有 native provenance 明确拒绝，不重算。来源绑定只表示受信进程内文件一致性，不是执行证明；完整数据库回滚、恶意修改同进程对象不在此资格内。

## 2. 新 NumPy 软件夹具

原 checkpoint 固定 156746 B、SHA256 `a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e`；它的 backend 为 hia-f64，runtime 与本资格环境不符。原件不修改，实际调用原 Stem.loads 必须仍得到 `model schema/runtime changed`。

fixture 阶段只用原21个数值数组显式构造新的 NumPy 软件夹具；逐 dtype、shape、原始字节核验全部不变。metadata key 集合不变，只有 backend/runtime/core_id/identity 允许且必须改变。backend 明示 hia-f64→numpy，不称恢复原 HIA 兼容；旧 runtime-only 诊断夹具不用作本轮输入。显式重新绑定构造一次，随后 loads/register 的内部验证构造另计为内部行为；不声称只创建一个 Python 对象。

建立独立 BASE_OWNER.sqlite：model/cell/lineage/session各1，events0、cursor0。0 Stem.step、训练、solver、随机权重生成、adopt。输出的新 NPZ 与数据库实际 SHA 由运行后原件给出，执行前不编造。

## 3. 四个软件事件和精确计算预算

SOFTWARE_EVENTS_V1.json 完整固定32坐标，每行未列坐标为0：

| seq | 非零坐标 | elapsed | 用途 |
|---:|---|---:|---|
| 0 | x0=+1, x1=.25, x2=−.5 | .5 | 正 receipt 与非零 nuisance 输入 |
| 1 | x3=.125 | 0 | 物理零时长仍然发生事件 |
| 2 | x0=−1, x4=.75 | .25 | receipt 更新及 cursor |
| 3 | 无 | 1 | 普通零输入事件；不标为历史 terminal |

这些是显式 authored interface controls，不是新随机轨迹或真实任务评估；0 seed、0 随机采样。原 Owner.step 与新入口在隔离数据库消费同一四行。seq1后关闭并重新打开两数据库；这只验证正常 cold reopen，不是崩溃/掉电实验。

qualify 的封闭预算：原 Owner.step 总入口6次（4成功新事件、1精确重复、1拒绝将 receipt 当输入）；新 step_event 总入口19次；原 Stem.step 入口10次，其中9正常计算返回（原4、新4、SQL回滚控制1），另1次 receipt域错误在原方法内拒绝、没有数值返回。只有四个 native receipt 成功持久化。profile 仅观察固定原代码对象的 call/return，不修改模型或增加 forward；逐次原返回字节即时 JSONL+fsync 保留。profile 计数是软件观察，不是机器级执行证明。

## 4. 十八个封闭软件 case groups

1. 四事件原结果、完整状态、所有特征/值F64字节一致；cold reopen 后继续。
2. 两实例调用真实 rollback 将 active epoch0→1；旧lease仍epoch0，重复结果/receipt原字节不变，0 forward。
3. 同序号换输入拒绝。
4. 同序号换 elapsed 拒绝。
5. 乱序拒绝。
6. 未包装的28维数组不是 Numeric32Event，拒绝。
7. 未包装的32维数组也不隐式接受。
8. NativeEventReceipt 不是原 Owner.step 的 numeric32 输入，拒绝。
9. 真实 finish 后已成功事件也拒绝。
10. 真实 revoke 后已成功事件也拒绝。
11. 原事件没有 native provenance 时拒绝，0补算。
12. 新隔离DB内预置 SQLite BEFORE INSERT trigger，正常一次原计算返回后拒绝 native insert；events/native/session三者均回滚为原状态。保留触发器和失败原件。
13. x0=.5 属普通 numeric32 但不符本模型 exact receipt，原 Stem.step 明确拒绝；无持久变化。
14. 私有副本 native payload 与其保存的 SHA 不一致，拒绝。
15. 私有副本特征顺序错误但重新封装为有效JSON，仍按版本契约拒绝。
16. 私有副本 producer identity 不匹配，拒绝。
17. 私有副本原 result/native receipt 同时写成其他session，显式会话绑定拒绝。
18. 八个 ingress 拒绝：28维、2×28、NaN、复数、超出box、elapsed NaN/负值/大于1e6；0 Owner/model调用。

拒绝控制只修改各自隔离软件数据库。涉及内容标识的控制检验协议/数据校验功能，不研究哈希弱点或构造密码攻击。每个拒绝前后全部表/原schema实际逻辑快照保持，所有11份最终数据库保留完整字节。

## 5. 独立 verifier

verify_native_event_v1.py 只用标准库，不 import producer/Owner/Stem/NumPy，不重新 forward。独立解析原/新 NPY header 和原始数组，重建 runtime/core/model/producer 内容身份；重读两阶段原 terminal、所有原输入/输出pins、完整状态/receipt/调用流和11数据库。

逐项核 18 cases、25个显式API调用记录、10个原Stem入口、9个返回/1个拒绝，以及原4/新4逐位相等。标准库 Fraction 对9个正常返回独立检查4 theta分量和28个线性输出的有限舍入包络：F64 u=2^-53，eta=2^-1074；71项dot采用 gamma143·sumabs+288eta；15项memory加缩放采用 2gamma33·(sumabs+1/2)+72eta。候选不依赖这套检查完成计算；此处不是新模型推理/新的任务证据。原 hidden 递推以固定原源码和实际 original Owner 对照为软件oracle，未声称独立重推所有非线性函数。

## 6. 资源、原件与失败处理

三个阶段使用固定 CPython3.12.16、NumPy2.3.5、SciPy1.17.0、x86_64/little 与完整解释器SHA。每阶段唯一子进程：60秒child wall、CPU40/45秒、AS1GiB、单CPU、BLAS1线程、nice15、256fd、单文件16MiB、core0。要求32MiB可用磁盘。是 CPU 软件接口检查，没有 GPU/网络/ROG/Cargo/模型训练需求；不申请 Colab/Kaggle 长任务替代接口验证。

复用此前实际 wrapper 的 pin/retain/limits/group_empty/stop_group 五函数AST，仅更新scope/文件名/结果接口。每阶段新建独立actual目录，完整前后输入守卫；前一阶段必须0/full、child已reap、owned group空、无timeout/signal/error、所有原输出pins有效才允许下一阶段。60秒不是整个工具调用端到端硬墙，AS1GiB也不是整个进程树cgroup上限。

任何实际失败留原结果与清理记录并停止。不得悄悄修改metadata、shape、bit门、舍入界、预算或重跑；未知只恢复原session/path。完整包含所有阶段日志、终态、四原receipt、逐返回JSONL、case记录、11数据库与审批，立即保存Library。tmpfs不作为持久化依据。

## 7. 允许闭合的范围

即使通过，也只闭合新增原生事件/特征入口在这四个NumPy软件控制事件及明确拒绝case中的原Owner互操作、cold reopen、去重和事务回滚。普通原源码保持、历史2×28未接入、0采用、0工具动作。fast/slow历史观察器在线状态、真实任务新轨迹资格、HIA实测、崩溃持久化、链上共识/分布式执行/自动演化仍分别开放。
