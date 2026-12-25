# 真实模型 64 字 snapshot 接线：已核入口与最小范围

## 1. 当前可以连接的真实对象

本件是 SOURCE ONLY。读取了保存的源码、JSON 及 ZIP 中央目录，没有导入 Torch、解码模型数组、执行 HIA／Native、启动事务或改写原件。旧 12+4 实际结果已在 c58114650b2687704f901a4a170aafa85916cbbc；本件不重复该流程。

- 既有 owner 根：/home/qian-qi/.cache/ndu-hia-f64-continuation-owner-282018167c22-v1。
- 原 Git：e7744f404c7b8ef75198af62b73a7517c1e55214；前缀 research/ndu_completion_20261219/hia_f64_continuation_owner_20261222/v1。
- 真模型：JointLowCost，固定 model.py SHA a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891。
- 固定父：7103/STEP600.npz，491063 B / 5db6b548dbc168149038f868a8afdbb6e91af8a9d87007804ce8070c83c8b823。
- 固定候选：严格运行的 7103/k4；CANDIDATE_BIAS.npz 802 B / 68bc7011812a426992a2de5a4b01b550dd8e4dda904555d7fffdee6c21e352b4。
- 同一运行的 MODEL_ROLES.json 155991 B / b34554f703435c9b5a37e365f83f49b98b6abe1c8aae720afa41211fbb2b5b0c，已分块完整读取、版本绑定、全 SHA 复核；21 个参数/buffer 角色，2069 次历史角色复制记录均保留。
- PROPOSAL.json 26102 B / f77a0037ff0411644f669463a60529618f6195e99f06948e715f5e6857e735bc。记录 64 个 changed_words；本件不重解 LP、不改候选、不重做质量评价。

## 2. 精确 512 B 映射

|层级|真实名称|含义|
|---|---|---|
|原 checkpoint|parameter::model.theta.image_refiner__2__bias.npy|原 ZIP 成员；中央目录大小 640 B，包含 NPY header|
|实际模型角色|parameter::theta.image_refiner__2__bias|torch.float64，[64]|
|候选 NPZ|image_refiner_2_bias.npy|802 B 容器内的单一数组|
|被替换 payload|64 × little-endian u64|512 B；保持原 binary64 位模式|
|新完整隔离快照|按 21 个完整角色名排序拼接|119864 B；选区 [75672,76184)，不对应 ZIP 文件偏移|

父选区 SHA：1b04f721bdfeaac6183b7a856f054af6967e50d55ce8c1ff2f48cfb6ec2aa94e。
候选选区 SHA：467026fe58c4bd6a7e7a1ee09a16da1fa21aab35c2e072c867c85837be1af40e。
完整父角色表 canonical JSON SHA：fd2169073ee8ab250561da61efce8beb8fdb267ac996fc7f7ecfeb1e39ed4710。
完整候选角色表 canonical JSON SHA：3d2063eaf0a162f731ea0982764eab60401caf8446c4f29574a9cf1b04657f5d。
其余 20 个角色 canonical JSON SHA：9923716b6e79f69fd658e6adab925b37038589c4e701e948fbf7ab3c6ffea2f2。

这些后面三个是完整角色身份表的摘要，不能写成完整模型 raw blob 的摘要。完整父/候选 raw blob 尚未在新根物化，其实际 SHA 槽保持 null，未来必须从真实输入构造并逐角色核验后才填写。

## 3. 完整模型字节来源

pinned_inputs.load_model 的原契约使用 generator 16 个张量、actor 的 standard_weight/standard_bias/mean/scale，并与 STEP600 的全部 18 个 model 参数逐字比较。STEP600 的其余训练状态、critic、sampling、batches 不进入 JointLowCost 参数对象，但完整原容器的 SHA 与 91 成员目录仍绑定。

新薄 reader 只使用标准库 ZIP/NPY 字节读取，禁止 pickle、对象 dtype、路径抽取和模型 import；18 参数从 STEP600 取出，再与 generator/actor 对应成员逐字核同。mean/scale 从 actor 取出。costs 是原固定 model 构造器的 6080/9568/14496/11296/14496 按 10/100/100/10/100 重复的 binary64 常量；必须严格等于原保存 buffer::costs 的 SHA bc813542a8d9dccd54a8111e61890345f82728f11c2007f9af93f228bd4eb0c0。这不是以新估值替代模型 buffer。

没有保存完整候选 checkpoint。新候选完整字节只能在自有目录由上述真实父快照及这 512 B 原候选组成；逐角色验证其余20项完全相同，保留原容器/角色/提案来源。它是隔离模型 snapshot，不冒充原 STEP600 可恢复训练 checkpoint。

## 4. 可以复用的真实接口及两处确定增量

SnapshotOwner 位于 references/owner_metadata_v2.py：SQLite FULL/WAL、typed-wire 全 head 比较、durable _begin / _finish / _replay、unknown 保留原样。F64BiasOwner 位于 source_v1/bias_owner.py：整方法 flock、逐字前后预留、_apply、_publish、_poison 可复用；quality decide 不被改写或旁路后称科学采用。

旧 host_backend.py 固定旧安装身份；新独立适配须精确绑定本次已证 isolated installation、Core ad153491aab647dd864dac38609ea444f5cb4c46854fbdcb263cbae2910277e5 与 ELF 1fee966958990f0331a89307382ebf0a42d81eaf092e0e8c89c9d10bc8a4cc6b。

另一个确定兼容缺口：旧 host_backend.invoke_word 要求返回 generation 为 int；固定 Hepta _reference_slot_acquire/_reference_slot_lease 实际保存、返回 canonical 十进制 string。新适配精确按原 u64 字串和同一 retained lease 核验，不把 Python 数值相等当身份相同。旧源码和 fake 资格保持原件。

## 5. 最小事务范围与可执行出口

拟新增三个薄部件：真实 NPZ→完整字节 snapshot reader；复用原 owner/ledger 的 isolated model-copy stage→commit→restore；绑定实际 isolated HIA 服务的 qualified word backend。另提供单一 orchestration 入口，不复制或重跑 12+4。

事务仅操作新 owned namespace 的不可变全模型字节与 SQLite head。先核全父/候选/选区，再预留64 forward＋64 inverse；stage 完整返回才保留候选；commit 明确为隔离副本的模型字节发布；随后同 held lease 反向64字、逐字恢复全部119864 B，再发布恢复 head。任何未决调用或保存/时限错误保留 intent/unknown，不自动重试、清理 reservation 或发布 ready。

这条路径没有 forward、训练、采样、LP、质量重评分或浮点 continuation 求值；注册 Linear MAC 不适用，HIA 调用/控制墙钟/IO 单独计费。三条历史质量/五门判定不在本事务内伪造。本件不产生 production adoption。

未来真正执行仍需要：新 owned 隔离服务状态副本、由原正常 hia_adopt 条件接口给固定已证字函数建立的测试 slot、同一新 slot 的真实 acquire_slot lease、实际 outer H 及完整输出。原完成的 12+4 store 当前 slots/versions/leases 都为0，因此没有可声称已持有的 lease。本件不手填 lease，不直接修改服务 slot 表。

原 context 每次 lease 调用 cap 为10000 ms；128 次最坏预留需1280 s，不能声称塞入旧12+4的180 s执行窗口。完整新请求预算须由 Root 在源码审阅时显式冻结；当前不提交请求。

## 6. 准入和复查边界

真实完整源/输入/角色表均在同目录 MODEL_INPUTS.json 逐项固定。当前只能宣称“已定位且可实现的真实模型字节接线”，不能宣称模型 snapshot 事务、128 Native 调用、质量采用、Final Native V3 运行或全局 NDU 已通过。旧 negative_u64 incorrect、旧 UNKNOWN 和现装 runtime 均不变。
