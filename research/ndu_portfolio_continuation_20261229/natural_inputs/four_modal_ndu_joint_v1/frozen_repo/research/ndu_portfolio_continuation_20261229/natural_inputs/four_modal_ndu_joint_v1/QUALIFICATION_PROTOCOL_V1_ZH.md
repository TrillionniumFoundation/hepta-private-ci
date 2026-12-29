# 四模态 NDU joint：固定执行资格 V1

本候选只供源码审阅。六件 core Python、两篇 core 文档及依赖记录沿 CORE_CANDIDATE_V1 282a61c6a0321b951593e9f8b4df6b914c5a9f7431a88a9f1e428c9b25950e7b，不修改原算法。Root core review 6bbc1ef9629f321f3923e5ab3f68ef1930648d92f956e86ccf46ec2f76327fc4 与独立物理/恢复 review 9b4fe317368fd3a63f0a3e3c9644b5d109f8d028ac9b4f1b8ef3b819760502c0 已通过。旧 QUALIFICATION_PROTOCOL_DRAFT_V1_ZH.md 原件保留，不覆盖。

## 执行前的真实依赖门

科学入口必须取得已审核的源码 freeze、ACTUAL_DEPENDENCIES.json 及其原始 SHA。后者必须恰含七份原件：macro binary、最终 macro source-freeze、QUALIFICATION、NATIVE_OUTPUT_SEAL、four-functional source-freeze、实际 QUALIFICATION、实际 runtime receipt。所有路径必须为绝对正常文件，bytes/SHA 逐项一致；不接受 pending 或占位数据。macro 必须为 39 valid / 24 malformed、85 Fraction / 87 Decimal、完整 2478 state / 10259 edge 精度通过的原件，NativeIdentity 的五项身份同时吻合。原 macro 科学资格不在本阶段重跑。

原 four-functional source-freeze 固定为 1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5。实际功能资格须通过原 19 拒绝、三条物理完整路径、参数/RNG不变门，并与本次真实 registry generation/resource 相同。runtime receipt 逐字封存供独立运输审核；Python 不通过猜测 provider 状态字段声称整树资源合格。完整执行前后重新核验所有依赖。此文件不是 RUN_FREEZE，也不提供实际运行批准。

## 固定目标与 A：完整实际执行

H36、四轴完整预算、owner quota80、原四请求与权重、原视频 0.5 CU 声明偏好、holding margin256 及固定 NDU profile 均不变。实际原 native 表及其全状态/action/TAIL/输入身份检查决定动作；不读数学 oracle 选择策略。

A 注册五成员，经过 owner setup 准入后启动原 binary 一次，依原表执行全部36槽，再联合 stop 全部 unfinished 模态、close。service 两 ticket，WAIT 单 ticket；TAIL 只持久化决策，仍逐槽实际 WAIT。实际模型 root hooks 在计算入口独立检查同一 pending batch、两张 ticket、已扣预算、epoch及操作数；Linear/事件 hooks 独立累计前三物理轴。第四轴取真实 committed emission 的 tensor 字节，不能用序列化字节代替。

每个最终状态在断言前私有保存；中途异常保留最新数据库已提交状态。完整 native 输入/输出/receipt、全部 ledger、原始计时、逻辑输出、实际 serialized snapshot 尺寸和参数身份均保留。原 codec 每成员4MiB、owner retained64MiB 是实际通过门，不以源码上界冒充实测。没有“全部模态必须被选择或完成”的门；按实报 selected/completed 模态。

## B：真正提交后崩溃和全五成员恢复

第二请求独立 setup 一次。其完整原表必须与 A 相同，否则保留失败不重跑。只从实际表读取轨迹；有 WAIT 则在第一个 WAIT commit 后崩溃，否则在最后一个 initialize commit 后崩溃。这个规则不修改策略。固定位置后不再需要任何 initialize；无 raw 恢复仅对该位置之后成立。

包装原 owner.complete_batch：原事务提交并返回新 frontiers 后、JointForward 获得返回值前，保存实际 returned frontiers、数据库视图、controller 摘要、hooks、原始费用、source/依赖及资源记录，os._exit(74)。此成功故障夹具不写 tensor snapshot，唯一恢复状态在原 DB 中。

新 PID 的输入目录只复制原 weights/config/manifest 元信息，五份 raw 文件全部缺失。restore 全五成员一次；每个 epoch+1，其他当前 frontier/状态字段和 reservation 余额不变。恢复时独立 hooks 必须零；raw loader 与 NativeRunner.solve 的拒绝钩子分别记录尝试次数，均须零。用实际旧 returned coordinator frontier 做一次 stale 准入，必须拒绝且原账本/计数不变。

随后完成原有全部槽、cleanup/close。读取 DB 的所有 committed outputs，包含崩溃前输出，逐 tensor/字节与 A 比较；模型状态、模型内 RNG、controller 的语义字段、owner accounting、原计划和费用相同。只排除 wall/kernel/serialization 时间的字节比较，原时间数据仍保留。参数和全局 RNG 不变；B prefix+resume hooks 等于 A 的实际 hooks。输入和路径已锁定，不因比对失败修改门。

若实际路径没有 TAIL，tail_selected=false、tail_mode_restored=false、tail_recovery_coverage_missing=true。普通无 raw 恢复成功不能算 TAIL 恢复已覆盖。核心功能通过与 coverage_complete 分开，绝不强制改计划来取得覆盖。

## C：实际已经收费的规划失败

第三请求不执行模型 forward。唯一故障 hook 在 native 输入 encoder 返回位置把固定版本首行替换为非法版本；仅 C 使用，源文件/binary 不改且 finally 恢复函数。owner setup 已准入后启动原 binary 一次，必须原进程非零退出且非超时，保留全部 stdout/stderr/input/receipt。没有成功 policy 或 U，未知 work 和 utility 必须为 null，不填0。

coordinator 已预留的1次 operation 不退；四物理轴无模型支出。再次 setup 和 fresh restore 都须在新增 native/NN/raw 之前拒绝，账本完全不变。A/B/C 总计恰三次 native launch，resume 为0；本阶段不再添加 value-audit native 调用。

## 16 个纯 decoder 变异

由 A 实际 raw TSV 固定派生：四个 BIND 分别错误；INPUT sha；PROFILE bits；COUNTS；删除 STATE；非根 optimal upper 低于 policy lower；服务 ordinal 越界；删除 TAIL；TAIL remaining；terminal choice=TAIL；ROOT gate=0；authority 非 DENY_ALL；末尾 LF 缺失。每项原变异先0600/fsync落盘，再 decode；逐条 partial 记录先于断言，原件均保留。前后 runner_calls/physical_meter/owner 摘要不能改变。不能把这些输入接线探针写成重复的数学资格或模型运行。

## 固定资源与失败取证

源码预声明科学树外层240秒、1或2 CPU、整树2GiB；入口继承每进程 AS2GiB、固定 Torch threads2/interop1，内部总180秒。两个 child 各最多60秒并受父剩余期限限制；native 内部仍30秒/1e7 work，无参数提高门，外层45秒。最终 transport/RUN 需另审，使用已资格 subreaper；整树停止并 ECHILD 后才能把日志/原件作为稳定归档。child 超时不读取部分成功结果，不重试；父故障 context 可是未静止观察，最终静止必须由外层回执证明。

输出目录必须新或空、原文件独占创建。每阶段私有 tensor/DB 原件在比较前保存；普通异常保留 bounded JSON 上下文、trace、真实 hook/native/raw 计数，取证写入失败不能盖掉原异常。退出74单列为预定故障，不计作未计划错误。所有 PT、DB及sidecars、weights、raw、fresh输入均私有；公开白名单只取源、有限数值表、计数及无tensor的 JSON/日志。

最终明确给出 execution_complete、core_functional_passed、tail_recovery_observed、coverage_complete。前两项成功允许实际 TAIL 覆盖缺口仍为真；没有单一 passed 字段掩盖缺口。W下降、相对baseline收益、自然语义质量提升都不是通过门。本阶段 generation 区间/gap 与实际 setup 费分开；完整 setup-inclusive 递归效用若要评估须另冻入口，不能反馈原计划。
