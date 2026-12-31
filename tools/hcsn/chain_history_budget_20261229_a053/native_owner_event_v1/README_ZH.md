# Native Owner Event V1：原生事件收据的有限软件资格

本增量保存新增 `NativeEventOwner.step_event` 的原文源码与一次实际资格证据。fixture、qualify、verify 三阶段均已唯一执行并取得完整 exit 0；18 个软件 case groups、173 个资格谓词、1837 个独立复核谓词通过。四个 authored numeric32 事件产生四份原生收据。本次没有新的任务采样、训练、求解或模型采用。

## 来源与发布分支边界

实际资格使用 `hepta-private-ci@ce74c9f0c8a7d09748f91271f39b8fe4f5457853` 的完整固定运行依赖。后续 main `305348a50f1679a5c3e1c618a7143ae3824d9773` 的 17 个对应条目与这些原件 Git blob/大小相同；该身份核对不等于在新 head 重跑。

本增量的发布父提交是研究分支 `fdbeffd5cce7ec7d7ad0b186887ea5d02a1e051e`。来源比较实际读取了其前身 `7cf62c598bad441f535f3c94aa6687bce5fbaab1`；父代理已逐件验证随后两处隔离研究目录的新增，原 Owner/model 未变（范围与依据见 `source_identity/PARENT_ADVANCE_BASIS_V2.json`）。该研究分支的 `owner.py` 与实际固定版本逐字相同，但 `model.py` 不同：

| 文件身份 | 字节数 | SHA256 |
|---|---:|---|
| 两处相同的 owner.py | 15179 | `12e4e8d9ec0290c92b10179a89e8d7d2d5911aa23ce01d8e035443464b3005bd` |
| 发布基线的 model.py | 15362 | `9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b` |
| 实际资格的 model.py | 15886 | `886f48b9295c16763c3c0e8caa8dd3df5caf86171bf16a3cfc2c595787d9f9b1` |

具体差异仅在 `Stem.edit` 的物化 F32 有限性、更新范数检查和报告项，见 `source_identity/model.py.TO_QUALIFIED.diff`。整个 model.py 字节参与 runtime identity。新增接口严格绑定实际 15886 字节版本，因此在未改动的上述研究分支运行环境中应拒绝来源不符；本提交没有修改原 model.py、放宽守卫或宣称发布分支已通过运行资格。

`qualification/` 保存原四份资格脚本，`frozen/` 保存原计划、协议及输入身份。脚本和计划保留实际执行时的目录及 argv，不能把发布目录直接当成已准入的新执行目录。完整固定运行依赖、模型、数据库与所有原件在文末 Library 包中；本目录用于审阅及逐件重建核对。新执行需单独明确来源和计划，不覆盖本次实际目录。

## 接口和状态语义

新增独立模块继承原 Owner，不覆盖原 `Owner.step`。输入必须是不可变 `Numeric32Event`；结果是独立 `NativeEventReceipt`。同一 SQLite 事务保存原 events/session 和新增 native_events_v1，包含此次原 Stem.step 的输出、原生特征、完整前后状态及租约/来源身份。

本软件夹具宽度 64，原生特征是 71 维：64 个 hidden、4 个 theta、receipt、unknown_receipt、bias。模型输出为七个 family 各四个分数，即 `(28,71)` readout。它与历史研究 `(2,28)` 二分类字段不同，未进行补零或强制转换。

每次调用先冷核当前模型 payload、来源及租约。重复事件仍检查关闭/撤销和原收据身份，随后返回既存收据，零 Stem forward；普通旧事件若没有新收据来源则拒绝。active epoch 变化保留旧租约，旧 session 不会隐式切换模型。

原 `hia-f64` NPZ 156746 字节保持不变，实际仍被原 Stem.loads 以 `model schema/runtime changed` 拒绝。新 NumPy 软件夹具显式只改变 backend/core_id/identity/runtime 元数据；全部 21 个数值数组的 dtype、shape 和每个字节相同。原 HIA 执行没有取得本次资格。

## 实际结果和原件

| 阶段 | 完整终态 | 外层秒数 | 原输入守卫 |
|---|---|---:|---:|
| fixture | exit 0，child 已回收、owned group 空 | 4.135428307 | 34 项前后相同 |
| qualify | exit 0，child 已回收、owned group 空 | 5.988093047 | 34 项前后相同 |
| verify | exit 0，child 已回收、owned group 空 | 4.627157188 | 34 项前后相同 |

`actual/` 保留三个原 TERMINAL、RESULTS、STARTED、dispatch/plan 和 stdout/stderr；资格阶段保留 18 个完整 case、逐调用记录、逐返回 JSON/JSONL、四份完整收据及数据库身份。`evidence/` 给出实际汇总、只读存储成本和原派发前守卫。

观察到原 Owner.step 6 次入口、新 step_event 19 次入口、原 Stem.step 10 次入口，其中 9 次完整计算返回和 1 次原 receipt 域拒绝。没有追加 forward 来做记录。原四次与新四次返回的输出、特征、完整状态逐字节相同；在第二个事件后正常关闭并冷重开继续。重复事件 Stem 增量为零。

18 个软件 case 覆盖明确输入/时间/顺序、关闭/撤销、原事件缺新来源、收据身份/特征顺序、租约绑定及事务拒绝控制。SQL trigger 控制实际在一次原计算返回后拒绝插入，events/session/native 三类变更一起回滚。完整 11 个数据库保留在 Library。

独立 verifier 只使用标准库，没有导入候选、Owner、Stem 或 NumPy，没有 forward。它独立重建模型/数组/来源身份并检查完整记录；对九次完成返回按 Fraction 核查四 theta 与 28 线性输出的有限舍入包络。非线性 hidden 递推仍以固定原实现和实际原 Owner 对照为 oracle。

## 实测记录成本

| seq | 收据 JSON 字节 | 前状态 NPZ 字节 | 后状态 NPZ 字节 |
|---:|---:|---:|---:|
| 0 | 19840 | 3682 | 3681 |
| 1 | 19843 | 3681 | 3681 |
| 2 | 19848 | 3681 | 3683 |
| 3 | 19860 | 3683 | 3683 |

四收据共 79391 字节；八份前后状态共 29455 原始字节，在 JSON 中使用 58910 个十六进制字符。每次原生特征 568 字节，输入 256 字节，输出 224 字节。基础数据库 200704 字节，原 Owner 四事件数据库 208896 字节，新接口四事件数据库 299008 字节；新增记录相对原 Owner 为 90112 字节，页大小 4096、freelist 为 0。详情见 `evidence/STORAGE_COST_V1.json`。

这些是固定软件事件的记录大小。冷 payload 加载、文件守卫及完整状态编码具有工程开销；零 forward 重复请求也会执行这些检查。本轮没有持续 TPS、网络吞吐、崩溃/掉电持久化、生产部署、任务泛化、在线历史 28 维状态或自动演化结论。

## 完整持久原件

完整包 `Hepta_Native_Owner_Event_Complete_Actual_20261229_V1.zip` 共 128 个成员、1330098 字节，SHA256 为 `57df870e560eb5c0b1afd6180578275734a123eccaaa7648a94c1af23613f3cc`。完整 ZIP、DB、NPZ 在 Library，Git 中保留其身份及可读原文。Library 身份见 `COMPLETE_ARCHIVE_REFERENCE_V1.json`；临时文件系统没有被当作持久保存证明。

原冻结协议中的“未执行”描述按原字节保留，表示冻结时状态；本 README、三个实际终态和汇总明确区分执行后的事实。`PUBLICATION_CONTENTS_V1.json` 列出此增量每件文件身份，原文项未经过重新序列化。原普通源码、旧权重和 HIA 拒绝保持。
