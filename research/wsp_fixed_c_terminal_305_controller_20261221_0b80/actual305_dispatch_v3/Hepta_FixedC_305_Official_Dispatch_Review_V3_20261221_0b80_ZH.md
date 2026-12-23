# 固定 C 的 305 例实际派发包：本地封存与正式路径绑定

此包承接原科学事件 fixed-c-terminal-305-v2，采用已审 v3 有界聚合器。ROOT_APPROVAL.json 已保存主线程对这一固定事件的明确执行批准。当前包制作时尚无 provider plan/execute、实际世界构造或评价。

## 已完成与未完成

本地原 prepare_batches.py 经冻结 launcher 只执行一次。20 批覆盖原轴 0..304，19 批各 16 例，最后 1 例。PREPARED_INDEX 原字 SHA 为 aacf0440e6e95f2ac4d2f745961dafa286942dc3f6cbc76f2be4955eb66092a3。每批 dispatch_attempts 为 0。20 批最大私有输入总量 367,912 B，最大单文件 227,213 B；声明为 3 个文件，符合正式 4 MiB/文件、8 MiB/批、16 文件的输入限制。

独立 opaque 审计再次核完整 305 轴、全部角色、2290 个归档对象的原字身份、各 manifest 和 mode/owner；它只读外层容器，不解开科学 gzip、不导入算法。原始构造目录 5,389,961 B。审计原件 OPAQUE_IDENTITY_AUDIT.json SHA a557e65e47753a757e1936fddb8ee7664359e83760e42be554388a5c075917d4。

498 项纯合成聚合资格已经一次通过，协议 c173e853f0b172ea5753acfaca14984170d4ea1e3cc460484786343a92f6c5e4，RESULT 3b26553e406714467da83ba808e18b162c2859ca6d3eb2414e71b77130cfed8a。它不替代实际世界评价。原可选 /usr/bin/time 缺失的零启动失败与唯一正式 launcher 运行均留存，未重复资格。

科学源与完整资格包已推 Git 2dbe66bbc1c7bcb12bc55a95f4ae37ac632f0ca4。35 个 Git 文件已完整读回并核 Git blob；34 个与本地逐字一致，唯一 README 本地稿多一个末尾 LF，已单列保存，不涉及源码、协议、结果或二进制包的差异。

## 固定源和输入

- v3 协议：20d0de340d857ee01605ce7120170cf9cc5e812897520d03121707b506b8ac03。
- source manifest：27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add。
- 科学 CODE.zip：730c288b5d987aedac336ad52348e78652f134c9ddc3816cd68ba6153c2288cd，67,275 B。
- stage_entry.py：ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714，18,713 B。
- 305 例主元数据：5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c。
- 固定 241 原归档：60,317,117 B，6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466。
- 固定确认 64 原归档：21,623,124 B，360598408e5a1cdff01e97eb2cb732018da15f0035178656a32ed8c1a3a77382。

本包含全部构造所需 opaque 数据、源闭包、主元数据和审批/资格身份。评价的 independent 原数据不在这 20 批 PAYLOAD 内。原 BATCH 保留仅作为身份引用的 evaluation_files 元数据；构造入口没有对应数据内容。后续必须先全部 305 候选封存，才能按同一固定元数据打包评价输入。

## 独立路径绑定

声明的新 ROG 根为 /home/qian-qi/wsp0b80-fixedc305-official-dispatch-v3-20261221。它是本次新建的明确任务路径，不是找回旧 /tmp 原目录。

rebind_paths.py 只对已封存文件作完整字节复制、owner/mode 检查与绝对路径绑定。original/construct 保存原本地准备字节；construct 保存新路径声明。BATCH、PAYLOAD、CODE、entry、科学参数和 request IDs 原字不变。允许变化仅包括 declaration 的绝对路径及其派生 hash、plan argv 路径和明确的绑定来源记录。绑定器不执行官方 plan/execute，也不解开科学工件。其结果将保存原/新 prepared index pin 和每个未改工件的完整身份。

正式 evaluate 在 2026-12-21 20:20:54 美东时间观察到 sunfo authenticated、profile_binding_ready、ready 均为 true，active_runtime_count=0。账户身份 SHA 1fd6411625081413fdab90518e3636ba9e9a830c41208aa895d13a3167f42ca9。此可用性是观测，不是资源分配保证；每个正式 plan/dispatch 仍须绑定实际新 runtime 与同账户身份。原完整回执在 route_evidence。

## 执行顺序和硬界

按原次序请求 c00..c19，每个 request 仅一次 execute。正式 CPU 子进程限额仍为软 45/硬 46 CPU 秒、60 wall 秒、1 GiB AS、单 affinity、nice15、nofile64、单文件4 MiB。阶段结果 ZIP 另限 3.5 MiB；科学 child 在 CPU40/内层 wall50 停新工作留出写盘余量。候选仍是固定 C 停止路径上的原提交或 STOP，零 own 到达质量默认 STOP，不改变方向、信息动作或停止时刻。

20 个构造正式回执全部 known succeeded、durable exit0、process group stopped、原输入未变后，才运行冻结 seal_construct.py 产生 GLOBAL_SEAL。数学不可行和明确的资源/算术失败保留在完整轴；它们不算资格通过。UNKNOWN 或缺失工件停止后续，核原请求，不换账户或新 key 补跑。

封存后再准备 a00..a19 的双 law 审计。最后有界 aggregate 保留逐根精确值；跨世界可选统计超位数/时间预算明确 unsupported，必需门不被削弱。全门要求双 law 逐根相对 E6/R3 均值不降、CVaR95 不恶化，且 IID/OOD 改善各严格为正。0 新 Actor、0 新世界、0 Bellman maxDP。新增终点表与随机控制的成本单列；额外价格0是研究口径，不是生产 NDU 或原196权重等价。

## 旧未知作业

Tomas 原全 DAG support preflight 请求 wsp0b80-risk-support-preflight-305-tomas-v1 / job952a45d1-418c-466a-a8ae-fbf79072039e 保持 UNKNOWN，未重试、未释放、未借预算。

另一个只读 ROG 路径查询 job1a29b3cc0d2-d253-6d1b 在同 job status 返回缺失 job directory；它不能证明原查询执行与否。此不确定性与新固定 C 科学事件分开保留。本包通过新独立路径复制已有原字，不声称恢复旧目录。

## 计时与持久化边界

原 prepare 的 END 是最终写盘前快照：process CPU1.129562775s，wrapper wall1.684323724s；工具观察 wall1.834988797s 分开记录。原 in-memory 工具返回在环境更新后丢失，不能伪造成完整原 JSON；幸存 stdout、START、END、输入/输出身份和后续独立核验完整保留。

源冻结时的 pending/0-dispatch 字段是历史状态，不改写旧冻结原件。实际派发状态另写新账本与原始正式回执。所有后续科学结果无论成功、不可行或失败均需保留并发布。

