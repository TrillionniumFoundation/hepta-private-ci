# B49 匹配梯度对照：最终完整源码静审

## 明确结论

已完成 `b49_matched_gradient_control_v1/full_source_review_v1/` 最终 core、资格、输入、五阶段 caller、完整资源合同及旧封套差分审阅，**未发现剩余执行前阻断，可在 ROOT 批准后机械冻结该版本。** 本结论不授权审阅者执行，也不表示资格、梯度或实际动作门已经通过。

本次没有目标导入、资格、优化器、模型调用或实际五载荷读取；只读源码、已给元数据，核 SHA/长度、Python AST 和文本差分。初审记录继续保留，以下结论包含其两项计数问题的最终闭合。

|对象|字节数|SHA-256|
|---|---:|---|
|FULL_REVIEW_INDEX.json|9,501|6bcfcdd09c4e82ea2e33872fb7c00c780240aa4519f1316aeb2dd72cab4ce7f1|
|REAL_PROTOCOL_DRAFT.json|9,009|f7dfde7858303f12252090088d05016233f2f495999d42b3611b8314eba2ca0b|
|ORIGINAL_TO_MATCHED_ENVELOPE.diff|25,828|89833588b4614372c4efc0d299562fc8d979242bb5bf5205d501d4fb30429adb|
|FINAL_SOURCE_IDENTITY.json|3,658|d14e299c284a4363be0f3070e424274b08e7a3ccf5b2de76cb1213ff94ab4e4a|

41 件索引成员共 253,894 B，全部长度/SHA 核合；20 件运行源共 120,526 B，与协议 source map 相同。独立从四件原封套源码重建的 unified diff 与保存差分全字相等。初审十件文件中仅 `phase_tasks.py`、`qualification.py` 改变，恰为已提出的返回时点和 partial ledger 收口；其余 core、输入和实际数学未变。

## 1. 匹配对象与信息域

目标、原父中心、49 可变字/147 保护字、1,977 原有理行、严格 margin、原球和 1,236 个教师正支持状态均沿原合同。两臂分别生成原 b 与 b+g 的提案；最终原 b 验收不动。g 的公式与已审直接精修 core `774a7d16…c811` 相同，仅从父参数及坐标域计算，不引用该修复的点、23 个活动行或乘子。

两臂均从 λ₀=y₀=0、t₀=1 开始，各固定 8,192 步。负对偶梯度、FISTA 动量及步长 η≤1/96873 的解析上界正确。每次完整行轴、不筛行、不据残差早停、不重启或择中间点。原变量强凸不意味着秩亏对偶强凸；有限 8,192 步的结果不能外推所有梯度方法。

原事件七份执行元数据只用于请求/start/durable/full-log/top-result/prepare-result/seal 来源链。旧 top metadata 已曝光而非研究盲，当前 proposer 不消费其旧结果选择超参。旧 active/proposal/multiplier/repaired-candidate 载荷不入白名单。五个允许载荷仅有原 prepare 的 hidden、scores、axis、parent、system，引用总字节 1,773,894，审阅中未打开它们。

## 2. 资格、阶段与独立性

prepare 先完成固定四个解析投影小例各 256 步及其他六项，共十项资格，写盘并 fsync 后才 `bind` 并开放实际载荷。初始白名单没有这五条实际路径。资格失败时，tests、各 tiny optimizer ledger、进入/返回和已验证梯度数均保留到外层；没有为修计数增加例子。

五个 fresh child 预建并等待单次 stdin release。顺序固定为 prepare→gradient_original→gradient_guarded→exact→actual。第二梯度臂只接收 prepare seal，不能读取前臂候选、轨迹或表现。父进程对前阶段全部 member 字节、manifest、RESULT、seal、完整日志、exit 与资源进行核验后才释放下一阶段。

两臂的完整或明确 numerical-incomplete 状态分别保留。数值提案不完整时允许记录该事实而没有候选；不会假称已完成 8192 步，也不自动补算。技术/预算失败停止后续。事件 complete、优化完成、精确可行、实际动作实现是不同层次，不能合并成一个“成功”。

## 3. 原行、对偶与真实 producer

终末 λ 从实际非负有限 F64 字重建精确值；原对偶和 guard 对偶分别为 D 与 D+gΣλ。候选目标来自实际正文的精确编辑范数，不能由浮点驻点关系替代。只有对应 primal 行可行、dual 可行和原字几何通过时才声明 P−D 的有效差距。精确负 gap 会先保存再拒绝。

全部候选与两臂精确审计先共同封存，再允许 actual 读取。finite/147 字/原球是实际调用前提；原内向行通过另报，保持此前已批准的“充分内向系统不等于所有 F64 参数的必要条件”范围。

actual 使用未改的 CachedProgram/原 joint_deploy 字节，保持48项矩阵乘、独立 bias、sigmoid、finite 门和 first-index 严格比较。共同父 1,236 个完整 Q6 和动作必须原字复现，才检查各合格候选；两个候选事前均绑定，不因前一臂结果选择另一臂。最多 3,708 次缓存头、0 新 encoder/BFS/DP/PMF。

全教师支持动作一致可在固定 own-law、初始分布、mask、费用、终止和支付下继承原教师 PMF；不能据此声称独立 law、未来世界、经济 NDU 或生产采纳。收到别的修复结果不会改变此固定两臂预算或超参。

## 4. 失败成本与资源封闭

`optimizer_call_returned` 现紧跟 propose 返回，先于 trace.close；关闭异常不再抹去已发生返回。目标 phase 返回也立即记账。内环各矩阵通道、梯度开始/返回/验证、轨迹记录和最终重建分别计数；资格 tiny 成本与真实 16,384 梯度分列。

每 child 写前分区为 4/8/8/4/4 MiB、另留父与日志 4 MiB；每 child 512 KiB 终末预留。轨迹逐条≤512 B、每臂≤4 MiB。父控制文本≤3 MiB，五份双通道日志各≤64 KiB；终末仍扫描自己的最多512路径核32 MiB总量。普通 Python audit 不是 native 沙箱，写后全目录扫描也不是全机磁盘硬配额。

CPU soft/hard 分区为 prepare 10/11、两梯度各30/31、exact20/21、actual25/26、父4/5。父 prefork hard31/soft4 默认 SIGXCPU 致命，预建五 child 后降 hard5；soft119为完成验收，hard之和125不是实时 cgroup CPU 总时钟。父 alarm170，外180+5秒 kill grace，H190；最终 stdout flush 后仍验父/总CPU及wall。源请求单CPU/nice15、各AS768 MiB、H960 MiB；实际落实仍须原 H 回执确认。

科研读取分区16 MiB、父输出读回64 MiB、每个数值阶段 runtime 哈希256 MiB分列。四个数值阶段前后 profile 均须与原完整身份相同；exact 纯stdlib。导入自身的共享库 I/O 不冒称计入该哈希字节数。ExactBudget 是方法调用及位数帽，不是所有整数比较或 CPU 指令计数。

子进程清理仅针对本次仍存活的自有 PID/process group；parent-death SIGKILL、完整pipe日志和原失败保留沿用已审封套。任何未知/超限/失败不换 key、不追加迭代或改门。

## 5. 冻结建议

可以保持这20源及固定输入/资源，仅按 ROOT 权限机械修改 authorization/status、附审阅引用并传播最终协议 SHA。必须在 create-only stage 全字读回后才由指定执行者派发一次；终态以后仍以原 H durable、完整日志及全部 phase/result/seal/profile 核验为准。无需为本静审新增资格或数值实验。
