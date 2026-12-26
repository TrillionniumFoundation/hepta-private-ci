# physical_ce_owners 独立审阅

## 结论

**未发现会阻断按现有 README 人工核验流程进行真实双 owner 执行的数学、分片或自适应求解源码缺陷。** 两节点的本轮响应确实决定下一轮 alpha；准备程序没有预先计算或读取最优 alpha；完整词表归一化、全局 N/M 分母及只加入一次 ridge 的计算一致。冻结源文件在本次检查前后完全相同。

这个结论不等于真实双节点实验已经成立。运行环境资格、原始 runtime/vendor 回执语义、未知执行状态的同身份收敛，以及准备/传输/失败尝试的完整成本台账，仍是实际派发和结果验收时必须分别闭合的外部证据条件。本审阅未启动远端、未读取真实 TRAIN/model/final、未修改冻结实现，也没有解决或重发任何 launch_unknown。

审阅的 SOURCE_FREEZE.json SHA256：

    2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4

范围为 wire.py、owner_worker.py、prepare_problem.py、coordinator.py、build_colab_task.py、PROTOCOL.json，以及 README、LOCAL_VALIDATION、CLOUD_INTERFACE_REVIEW。源文件逐项 SHA 记录在独立检查 JSON。

## 1. 数学与归一化

令已冻结方向为 D，训练行投影 s_i=h_i D，保护训练投影 t_j=p_j D。对于原始可写集合 C 和其余类的固定 tail，owner 在自己所持行上计算：

\[
\ell_i(\alpha)=\log\!\left[\sum_{c\in C}\exp(z_{ic}+\alpha s_{ic})
+\sum_{c\notin C}\exp(z_{ic})\right]
-z_{iy_i}-\alpha s_{iy_i},
\]

其中标签不在 C 时，目标方向项严格为零。owner 的二阶项是完整分布下方向变量的方差；不可写 tail 作为方向为零的一个聚合质量参与方差。因此 outside-target 行以及被压缩的完整词表都没有被丢弃。

owner 返回六个未归一化和与两个行数：

- CE 值、一阶导数、二阶导数；
- 保护项的半平方和、一阶和、二阶和；
- 本地训练行数与保护训练行数。

coordinator 使用全局 N 和 M：

\[
F(\alpha)=\frac{\sum_i\ell_i(\alpha)}N+
\frac{\beta\alpha^2}{2M}\sum_j\|t_j\|^2+
\frac{\lambda\alpha^2}2\|D\|_F^2.
\]

ridge 只由 coordinator 加一次；没有把两个本地均值无权平均。固定二次部分给出射线曲率下界

\[
\mu=\lambda\|D\|_F^2+\frac\beta M\sum_j\|t_j\|^2.
\]

准备中的 lambda 是原定义的 rho*trace(H.T@H/N)/d；Q=lambda I+beta P.T@P/M。方向由这个问题自己的完整 CE 父梯度得到，而不是把 rho 错当 lambda。全量 profile 还核对旧 cache 的父梯度 Frobenius 误差。

coordinator.gap 对 [0,1] 上的强凸下界取最优可行标量位移，公式与截断二次下界一致。使用 Decimal 计算已给定浮点 g、mu 的表达式能避免部分中间消减，但没有把浮点输入本身变成严格舍入包络。实现和文档都只声明数值射线 gap；global_gap_claim 为 false。

## 2. 新响应是否真正驱动 alpha

prepare_problem 的唯一科学计算是确定性裁切、tail 重压缩、父梯度和 Q 线性求解。它只读取 SHA 固定的 TRAIN，未读取先前 RESULT、已求得 alpha、calibration、model 或 final 文件。

next_step 从空历史开始请求 alpha=0；只有本轮导数为负才请求 alpha=1。若两个端点没有满足相应 KKT 符号条件，下一步为当前符号括区的中点。每个后续记录的 alpha_hex 必须严格等于由此前响应决定的中点。gap 足够小、端点 KKT、迭代上限和浮点停滞有不同终止状态。

advance 只有在本轮两份合法响应及其 transport/evidence 都存在时才 aggregate 并推进。owner0 已到、owner1 缺失时保持原轮次；重复调用只重建既有前缀，不执行新 owner 工作。顺序重建成本不计作新 owner evaluation。

独立局部验证使用两个凸二次反馈场：前面都请求 0、1、0.5，但 0.5 处导数分别为正和负。实际 next_step 分别返回 0.25 和 0.75，证明下一轮不是预先写死的已知解。

## 3. 分片、身份和来源

prepare_problem 对训练与保护行分别取 owner ID 模 2 的索引。packet 元数据携带明确原索引；worker 强制这些索引恰好等于对应 even/odd 列表。两个 owner 合并后完整覆盖全局范围且无重复；独立检查同时逐元素比对了实际 hidden/protected_hidden 与原合成行，避免只验证行数。

绑定链为：

1. 固定六源与 SOURCE_FREEZE。
2. 固定 TRAIN SHA、明确 profile、重新生成方向字节 SHA。
3. context SHA 与两份 packet 的 SHA/大小。
4. run、round、规范 alpha_hex、problem/context/source、packet 身份构成本轮 request。
5. response 绑定 request 原始字节 SHA、packet、run、round、alpha、context、problem 和 executed source。
6. transport 绑定该 request/response 的原始字节 SHA、来源、执行身份和保留的工具 evidence。

执行目录和输入路径拒绝 symlink；消息有大小上限，NPZ 禁用 pickle。本协议没有打开模型文件，因此“模型身份”的数值来源是被固定 TRAIN 的缓存来源，而不是一次新的父模型加载/参数读回。不能把本协议的通过写成当前远端模型文件也已通过身份核验。

同一 owner 跨轮必须保持 runtime 与固定数据 invariants 完全相同。最终结果还要求两份不同的观察到的 OS node identity。此 identity 是 machine-id 与主机名的摘要，README 明确说明不是硬件认证。

### 物理来源仍需外层核验

validate_transport 检查的是调用者提供的规范化 receipt 与 evidence 字节绑定，不通用解析不同 runtime/vendor 的原始状态格式。因此原始 status 是否真的成功、execution_id 是否真是对应科学 job、read_result 是否来自那个 job，仍必须由操作者逐轮核对。不能仅以 RESULT 存在或 unknown_replayed=false 这个字段代替原始工具证据。

同一 transport 的幂等读回不等于新的执行。未知状态只能继续观察原 provision/job/upload 身份；不能把新 job 当作“工具重试”来填补原未知状态。当前 coordinator 不含远端派发器，故不会自行重发未知 job；正确性依赖实际调度严格遵守这个既有规则。

## 4. Colab reduced 是另一个问题

两个 profile 明确分开：

| Profile | 训练行 | 保护训练行 | 可写类 | 特征维数 | 词表 |
|---|---:|---:|---:|---:|---:|
| full_cache | 2048 | 256 | 846 | 128 | 50304 |
| colab_bounded | 原顺序前 64 | 原顺序前 32 | 原排序前 16 | 128 | 50304 |

减少可写列时，原先被丢弃的选中 logits 通过 logsumexp/logaddexp 并入固定 tail。目标标签可以在当前 16 个可写类之外，CE 仍保留该目标的父 logit。裁切训练行也会改变 variance scale、lambda、Q 和方向。因此 reduced 的结果既不是全量问题的分布式复现，也不应继承全量结果的 gap 或质量结论。现有 protocol/README 和 profile ID 已作此区分。

Colab builder 将该轮完整 packet、request 和两份 owner 源码嵌入普通 code-file，并按完整 UTF-8 大小拒绝超过 262144 字节的提交；没有静默截断或偷偷切换更小问题。每轮重传整个 packet 的成本需要实际计入。

固定 OWNER_RESPONSE.json 是否会在第二轮冲突曾被作为执行疑点检查。实现作者提供的固定 runtime 源码摘录说明：hepta-runtime@818d86257d05f859e81ceff25f2f86e8f78e9d4c 的 hepta_colab.py 每个新 submit 使用独立 job_id/remote_dir；remote_runner.py 创建该 job 的独立 work 并以其为 cwd。由此按该固定契约，每个新 round 的 xb 输出不会与前一轮冲突。同 key/已有目录进入原任务观察路径。此项是对固定源码契约的核对，不是本审阅实跑了 Colab；实际版本仍应与所引用契约一致。

## 5. 成本口径和外部台账

RESULT 内的 owner_evaluations、worker wall/CPU 与 application request/response bytes，仅累计被接受的成功响应。submitted_colab_source_bytes 则单列每轮完整 Colab source 大小，未将其伪称 TCP 字节。prefix 重建不会重复计算已接受 owner 工作。

elapsed_wall_seconds 从 coordinator init 时刻开始，包含随后的等待与传输，但不自动包含此前准备和初始 staging。worker 的内部计时从 evaluate 开始，排除了进程启动、import 与传输；其 scope 已明示。

以下内容不能只靠 RESULT 的现有总数字闭合：

- PREPARATION 的实际成本；
- 初始 source/data staging 及每轮新 request/source 的实际上传；
- 失败、超时、unknown 和后续同身份观察的尝试；
- 外层进程/云任务的启动、排队、import、controller 工作与失败 CPU。

README 已要求另外保留这些证据。实际执行时应有一份按原始执行身份累计的追加台账，并把“成功已接受轮次小计”和“端到端全部尝试总计”分别报告。否则可以报告数学求解结果，但不能报告完整通信/计算成本，更不能据此给去中心化加速结论。

可选的最小强化方向是：为实际采用的 runtime/vendor 增加专用回执语义验证；检查一个单次 owner 执行身份不会被错误分配给不同轮次；对完整成本台账显式列出缺失项。它们是后续防误报增强，本审阅未修改冻结实现。若继续采用现有源码，外层人工核验与台账要求不可省略。

## 6. 实际完成的独立局部验证

先独立运行原有 5 项测试：全部通过，unittest 报告 3.868 秒。这包括真实执行生成的 Colab 脚本于本地合成 packet，但不包括远端 Colab。

另写 verify_physical_ce_owners_independent.py，使用新的合成数据与独立 70 位 mpmath 完整词表 oracle：

- 4 个组合：全量/裁切 × 非零/零保护训练特征。
- 各组合使用奇数全局行数，覆盖不等分片和可写集合外标签。
- 20 个 alpha 点逐项比对目标、一阶与二阶；最大绝对误差 1.1979598152688936e-15。
- 4 条完整自适应求解轨迹，分别为 21、19、23、22 次 owner 合并求值。
- 独立 70 位根求解得到真实沿射线最小值；4 个实际目标差均小于返回的数值 gap。
- 逐元素检查真实分片行、缺失/重复 owner 拒绝、错误行覆盖拒绝。
- 拒绝 run、round、alpha、problem、context、request、packet 和 executed source 不匹配。
- 拒绝规范 transport 中的 unknown 状态及标记为 unknown replay 的执行。
- 两种新中点反馈分别驱动到 0.25 与 0.75。
- 检查前后六源 SHA 与冻结 manifest 完全相同。

独立脚本总 wall 3.910 秒。数值验证只说明这些有限合成样例与数学实现相符，不把浮点 gap 升格为严格舍入界，也不把同一机器的两个本地函数调用称为物理双节点。

机器可读记录：

    /workspace/scratch/53fa14228509/audit/INDEPENDENT_PHYSICAL_CE_OWNERS_CHECKS.json

## 7. 绘图输入路径建议

现有绘图程序通过 CLI 接受路径，只固定内容 SHA，不需要改 renderer 或重新制图。

仓库中已经存在且 SHA 一致的缓存证据：

    research/pft_boundary_solver_20261214/continuation_20261219/evidence/CE_RAY_REAL_CACHE_RESULT.json

当前 FIELD_INVERSE_VALIDATION.json 仍仅在 audit 下。本次未复制或改动它。建议 root 将原始、相同 SHA 的该文件归档为：

    research/pft_boundary_solver_20261214/continuation_20261219/evidence/FIELD_INVERSE_VALIDATION.json

未来复现命令的 --cache 和 --field 使用上述仓库内路径即可；源 SHA 仍分别是 d9973491…638a57 与 88c43722…f6c7ca6。现有已经导出的 FIGURE_MANIFEST 中 audit 路径是当时真实读入路径，应保留为历史 provenance，无需为了改显示路径重绘或覆盖它。

