# Q147 保存对偶见证的动作约束定位

## 结果

本次唯一保存工件 join 已完成，进程 exit0。原4569个乘子中的23个正坐标，逐字对应到原 `ROW_AXIS.u32le` 的21个 development177 世界、23个状态。没有读取 CSR、H48、X85、世界图或检查点，没有新 LP、模型、DP 或原见证重新计算。

| teacher → competitor | 正乘子行数 |
|---|---:|
|1 → 3|7|
|1 → 5|3|
|3 → 1|1|
|3 → 4|1|
|4 → 1|4|
|5 → 1|6|
|5 → 3|1|

按已固定 `teacher_geometry.py` 的结构，动作1、2、3分别对应三个可变 Continuation 头，动作0、4、5的评分受到保护。这份见证的行动比较涉及 Q1 槽21行、Q3 槽10行，8行同时涉及两者；Q2 未出现在这些比较行。这里是源级变量槽的定位，没有读取各行实际系数，不能将计数解释成神经元因果贡献或权重重要性。12行在旧合同中带 early-competitor margin，11行不带。

`RESULT.json` 保留全部23行的原行号、世界 ordinal、状态索引、teacher/competitor 和对应 λ 的原 F64 字。世界身份由原 development177 索引 SHA `d95fdaad744e47fffafc4be0e9e5a607b5590489b393803503f1e59baae7b093` 绑定；没有推测公共世界名称。

## 动作码和受保护槽的实际源码依据

原 `joint_task.py` 的 `ACTIONS` 明确为 `(STOP, WAIT, READ, REPAIR, SUBMIT_0, SUBMIT_1)`，对应0至5；本任务不是直接买卖指令。源级映射如下。

|动作码|原动作名|本147参数族中的评分关系|
|---:|---|---|
|0|STOP|固定0，受保护|
|1|WAIT|可变 Continuation Q1，49词 affine 头|
|2|READ|可变 Continuation Q2，49词 affine 头|
|3|REPAIR|可变 Continuation Q3，49词 affine 头|
|4|SUBMIT_0|受保护的父终点评分|
|5|SUBMIT_1|受保护的父终点评分|

`teacher_geometry.py::affine_state` 只对1至3建立可变系数；0为0，4/5直接取保存父评分。`geometry` 要求49个 Belief 词原字不变。原 `policy_flow.py::root_flow` 将0/4/5作为终点，4/5分别用1−posterior/posterior作为正确率。三个来源的精确SHA在 `SOURCE_SEMANTIC_PINS.json`。这些是结果后的只读语义解释，不回填原事件输入或增加科学计算。

因此这份λ支持的是 WAIT、REPAIR 以及与两个提交动作之间的指定比较。没有根据23条支持行把 READ 头排除为整个系统的潜在障碍，更没有把这些比较称为全部无解原因。

## 身份和执行

原 `prepare_matrix.py` 明确写入四个 little-endian u32，依次为 `(case.ordinal, state, selected, competitor)`。原 seal 绑定 ROW_AXIS 73,104B / SHA `4e9570988fd889524360007481df6c49cfa79fb19f2a2d53a5db91f5b2f7d362`；实际 verified 结果绑定 λ 36,552B / SHA `3e8a932602e5b7927687b4ff9dbac9797bffd991e32ffddc40ed95b86423d02f`。两者均来自原已封存输出。ROW_AXIS 按同一远端 version 两块正规回收，完整 SHA 核对后才进入新 join。

源 SHA `3fce994b3cd36c434d01cbe7dc441e44ceef91bcd41b8178293197a974d36879`，冻结协议 SHA `5872229eb65678f5e044aac0064fa1846f4e112fc1fe325b7c78615373173256`，唯一 key `wsp0b80-q147-farkas-support-join-once-v1`。RESULT 8,933B / SHA `e578c3c598525e2a77ea08a729ae256c1d091acebab105ee5670d68f51bc2b38`。

严格输入读量156,635B、8项，包含本脚本和协议；输出文件和 stdout 按32KiB总量写前预扣。CPU硬限2秒，1CPU亲和、128MiB虚拟地址上限，4.8秒脚本alarm及5秒外部 timeout。保存结果后 fsync CPU 0.241377857秒；前一行stdout flush后CPU 0.243270277秒、脚本初始化后wall 0.021725459秒；外部执行工具wall 0.303262267秒。RSS峰值10,880KiB。后者包含更多启动开销，不能把脚本wall称整个进程wall。

第一次源写入因共享workspace ENOSPC失败，留下0B文件，尚无join执行。只迁移本任务可恢复运输JSON至 `/dev/shm`，原远端记录和原字输入保留；最终完整源另核身份。新结果也在明确的 `/dev/shm` 自有目录运行，完成后公开有限元数据以免本地临时挂载丢失。该文件准备失败不是科学失败，未触发重跑。

## 结论范围

这只是一个已验证非负对偶见证的支持定位，不是最小冲突集，也不证明任何单条行独立不可行。原不可行范围仍是原固定方向盒、冻结表示、仿射评分与原 teacher 约束；实际 F64 执行、其他表示/方向/teacher、NDU 最优性不因此被排除。无 margin 的进一步充分判据属于另一个已封存解析推论及保存结果检查，本事件不重新计算它。

本目录公开源码、冻结协议、有限索引结果和控制回执；不公开原完整 λ、ROW_AXIS、CSR、隐藏表示或世界载荷。0新模型、0新训练、0新策略质量实验。
