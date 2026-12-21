# A4b Stage2b-2 / Stage3：版本化 temporal attempt 与真实两帧恢复

本切片在研究 crate 内把 A2 的 scalar rows、原 credit receipt、HEPTACH1 candidate 接入既有 Store。产品 frame_store、raw/strict codec 与 A2 数值源码不变，没有第二套持久化日志。研究父提交为 946da28489353c42f9a648b421bcff27042aa51d；执行前合同为 0a2dfd1d422bca5501b059b6b3680118d16cd133。

## 持久身份与许可

TemporalProfile 的 PROFILE_ID 为 hepta.cell-head-training.extension.scalar-credit，SCHEMA_VERSION 为 1，单帧最大 1 MiB。data facade 固定的 extension MAGIC/domain 与完整 owner bytes、profile/schema/cap 一起进入 header 身份。owner bytes 包含训练/attempt/source/model owner 标识、scope 和精确预算。版本号是维护者协议；未来改变算法或记录解释需要新 profile/schema，字节头本身不证明未来实现的语义。

TemporalCreditJournalV1::create 只接受宿主原始的新空文件和独立空 witness，并核实际初态。宿主负责 create_new、目录 durability 和唯一 attempt 路由；元数据、协作式文件锁与 Rust borrow 不能证明全局 lease，也不允许用复制文件转移原许可。open 是冷数据入口，即使 Empty 也不能接纳；recover 不恢复许可。

preview 检查完整材料并产生供原 authority 管理者审核的用途描述，不授予权限、不计算 credit、不持久化。材料准备之前的 processing/source 权限仍需宿主持有。admit 分别读取 source-use/model-update 当前观察，绑定完整 owner、材料、用途和预算，在原 append 前消耗本 handle 的接纳机会。只有原 Store 持久化和 witness ACK 成功后才返回唯一、不可 Clone/序列化的 permit；CommitUncertain 不返回或恢复许可。

Permit::run 按值消耗许可。它重读 source-use，再进入原 model owner 的当前 consume 闭包；闭包内二次调用真实 A3 CURRENT，比较 actual accepted source receipt 与完整材料，才调用 A2 propose 一次。A3 回调只做有界本地计算；回调返回后，完成记录在 model consume 闭包内经原 Store 写入。顺序校验不是跨 owner 原子撤销/采用事务。

原 attempt 存在时保存真实 result、receipt/error、credit_calls、elapsed 与 payload。前置拒绝尚无 attempt 时保留 AdmittedUnknown 与实际错误，不补造 completion。失败值分开记录本次 model/source/proposal 入口次数；这些本次观察不能推断冷 Unknown 的历史调用次数。所有早退都消耗该 permit。

## 材料与授权边界

源关联来自真实 ArtifactOwnerService 的发布、文件回读、bundle append 和 CURRENT 重验；实际 payload 必须严格解码 HEPTACH1。payload digest、semantic head、bundle owner head、registry receipt 与声明 CellPartition frontier 各属自己的身份域。

source-use 的 current_frontier 等于冻结 request.source_frontier；本 profile 的 model-update current_frontier 是 accepted semantic head digest，不能与 registry/bundle frontier 混用。保存的观察只是历史数据，不能充当新权限。

ControlledQualificationAuthority 是明确的受控资格 owner：管理员核自己创建的完整 rows、payload、contract、坐标、scope、当前 bundle/manifest，再针对真实 preview 写 policy。adapter 每次读取原 policy 的 revision、启用状态、expiry 和完整用途；模型消费进入其实际 FnOnce 闭包。它不是用户 Memory、真实轨迹或部署权限。trait 的受信实现合同也不是任意第三方 adapter 的隔离证明。

真实 CellPartitionOwner 轨迹来源、用户 processing/replay/model-update 权限接线、部署采用、EVAL/selection、训练收益和 RSI 仍 OPEN。受控 frontier 不会被包装为已认证的生产轨迹。

## 实际执行与原字节

| 执行 | 结果 | ROG job |
|---|---|---|
| durable_round1 | 两处非 Copy budget 编译错误，未执行测试、无接纳文件 | 1a296b1febf-d253-216e |
| durable_round2 | 6 passed，覆盖 9 个真实受控案例 | 1a296b44e54-d253-219b |
| cold_round1 | 独立进程 1 passed，读取 9 个原 journal/witness | 1a296b8c446-d253-21e4 |

修正仅为 owners codec 借用 budget、fixture clone budget。首轮全部源、日志、两行差分保留。live 轮325输入；新增 ignored cold probe 后326输入，仅执行该data-only probe，不冒充再次执行原6项。

| 案例 | 历史状态 | 原 credit 事实 |
|---|---|---|
| candidate | Completed，原候选字节 | 1 |
| no-update | Completed，原 NoUpdate | 1 |
| credit-error | Completed，原 FutureFeedback/InvalidInput | 1 |
| precheck-source / model / current | AdmittedUnknown | 历史未知；本次 proposal_entries=0 的明确前拒 |
| admission-ack | AdmittedUnknown | 未返回许可，本次consumer-entry=0；不推断未知历史 |
| completion-ack | 失败保留原 attempt，恢复为同一 Completed | 原始1，恢复不追加调用 |
| cold-empty | Empty | 冷API不接纳，授权读取0 |

precheck-current 的实际错误为 Source(Manifest(ManifestTimeWindow))：A3 中的 manifest 时间窗先拒绝，尚未进入 CURRENT view/cache 与 payload consumer；不把该案例称为已经执行 signed CURRENT/cache 过期分支。

live轮总计4次实际原credit。cold probe不创建Fixture、learner或authority，只调用历史decoder和产品原文件opener；逐个核canonical admission/completion/payload，原文件与completed/uncertain快照字节相同。404输入文件前后全相同，新增credit为0；Unknown日志保留None。

retained archive保存404实际文件：原journal/witness，各阶段快照，canonical材料/完成记录，实际candidate，受控policy、本次拒绝观察及真实发布源工件。source-artifacts是原受控产品工件历史副本，不能当作原owner/锁或许可转移。manifest逐文件固定SHA-256、大小与路径，结果没有重生成。

## 验证范围

本阶段沿A4隔离Cargo.lock/Rust环境；锁在本系列内部未变，但与原仓依赖版本不同，不宣称已在原仓Rust1.96/原锁通过。根代理另做来源明确的组合资格。旧raw/strict字节兼容与17 gates是此前证据，本阶段不重复计数；temporal没有混用raw的material/base/mask语义。

解析、owner、磁盘、allocator/RSS成本属于宿主工作，A2数值预算不是整链硬时限。最后just fmt后不重跑本切片；实测、preformat与final manifest分别固定。根代理后续组合验证与scoped fix/fmt属于另一份执行记录。
