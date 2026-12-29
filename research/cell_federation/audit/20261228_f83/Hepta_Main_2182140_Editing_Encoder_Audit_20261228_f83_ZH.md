# Hepta main 2182140：editing / encoder 增量只读复审

## 结论

这批新增工作确实把 Python HCSNStem 的一个有限缺口推进到了真实记录：既有 100,824,092 参数 checkpoint 上，一个固定主体的 ACT head 补丁被本地会话采用，并在另一个进程冷恢复后继续执行相同输入。它不能据此关闭主体学习、生产授权、去中心化归因或独立任务净收益 blocker。当前 HAR 主体学习路径仍使用 BP + AdamW；截至本次固定提交，正式七组 × 三种子 GPU 对照结果尚未发布，冻结文件明确标为未开始。[editing 原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/RESULT_ZH.md)；[encoder 冻结状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/encoder/SOURCE_FREEZE.json)。

本复审对象固定为 main **2182140cc7345f7901e5e6541736449bcb6163ce**，基线 **a09f6a410113eea200c5d4651d1c61d8dc7e0fea**。Root 提供的完整 tree 增量为 14 commits / 412 新 blobs；本审查不把 compare API 的 300 文件截断当完整 inventory。本审查实际全文覆盖 editing 的 10 个工具/协议/说明文件、encoder 的 10 个工具源，并读取其关键原始 REPORT、STATUS、TRAIN、协议和结果目录。43 个取得文件共 288,039 B，逐件重算 Git blob 与 UTF-8 SHA-256；43/43 与取得身份一致。零模型导入、零 forward、零拟合、零旧测试重放、零 Git 修改。

## 1. 0.1B head 采用：真实成立的范围

| 项目 | 原件读回 | 可支持的结论 |
|---|---|---|
| checkpoint | 100,824,092 参数；原 manifest c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c；CPU Float32 / 2 Torch threads | 已有 checkpoint 的实际加载记录，不是新语义预训练结果 |
| 流程 | baseline / adopt / resume 三 PID；三阶段 returncode 0；54 条检查均 true | 一次 base → edited head 转换、同进程锁内竞争与另进程恢复的有限功能证据 |
| 采用 | cursor 3、generation 7 → 8；两候选恰一赢家；b / ready 原字节保持 | 已有会话状态可在固定主体下延续 |
| 目标变化 | 请求 ACT[0] +0.03125，实际 +0.03124997951090336 | 达到预定单个数值输出约束 |
| 保护锚点 | 两个给定 hidden 锚点最大误差 2.9802322387695312e-8 | 仅有限给定锚点保留，不能推广所有旧任务 |
| 恢复 | 记录 hidden、7 heads、b、ready 共 10 组数组相等；adopt / resume 的 SUFFIX.npz 同 Git blob、同 215,934 B | 固定实现/数值 profile/相同未来输入的冷恢复一致性 |

本轮直接读完三份 0.1B REPORT，重新汇总 54 检查、三 PID、计数和 REPORT 摘要；不是只转述结果说明。来源：[baseline](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/pocket4_v1/results_0p1b/baseline/REPORT.json)、[adopt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/pocket4_v1/results_0p1b/adopt/REPORT.json)、[resume](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/pocket4_v1/results_0p1b/resume/REPORT.json)、[实际外层状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json)。

状态保留的理由是该实现的 heads 不反馈进入主体；所以同主体、同旧状态、同外部输入时，head 更改不改变 hidden / next state。真实 agent 行动若改变环境，后续输入可能随之改变，该条件就不成立。补丁目标是 fixture 明确给出的数值 delta；没有在这次会话中获得语义监督，也没有检验独立任务成功率。这些界限与实现及 README 一致。[session.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/editing_continuation_20261228/session.py)；[接口范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/editing_continuation_20261228/README.md)。

## 2. v2 修复有效，但不得把 v1 大模型记录改名

session_v1.resume 对 marker / transition 先哈希再重新打开解析；v2 的 verified_json 将同一个有界原始 buffer 同时用于哈希和 JSON 解析，修复该具体 TOCTOU。v2 新来源绑定同时包含 v1、v2 和 READBACK_V2。两项确定替换控制分别在 ADOPTED.json 或 transition.json 首读后更换自洽的 marker / transition / state，原可信 marker 下实际拒绝，现存会话不变。[session_v2.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/editing_continuation_20261228/session_v2.py)；[替换控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/editing_continuation_20261228/readback_checks_v2.py)。

v2 原登记为 37,212 参数 smoke、56/56；本轮直接读其 EXECUTION 与 17 项 resume 记录，包含这两个新增拒绝，56 总数另与已发布 COLLECTION_VERIFICATION 对照。**没有 v2 的新 0.1B 运行**。v1 的 0.1B 54/54 保持 v1 身份；本次修复不追溯认证 v1 的并发换文件行为。prepare / adopt 仍依赖调用者保证外部 artifacts 在操作中不变；不构成跨文件原子事务、跨进程 writer fencing、生产 source grant 或任意断电恢复。[v2 运行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/local_v2/EXECUTION.json)；[v2 resume](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/local_v2/resume/REPORT.json)；[v2 契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/editing_continuation_20261228/READBACK_V2.json)。

## 3. 成本：存在真实计量，尚不是完整 lifecycle 或 BP 优势

| 0.1B v1 原记录 | 数值 | 解释 |
|---|---:|---|
| 外层 suite wall | 32.224454943992896 s | 包含各 worker 启动/导入和 worker 写出；不等于完整训练生命周期 |
| 三 worker 内部 CPU 之和 | 24.516458229 s | 各 worker 在 imports / configure 后开始，非完整进程树 CPU |
| 最大单 worker peak RSS | 1,179,828 KiB | 不能冒充全部并发进程峰值 |
| 实际 body-event forward attempts | 18 | 7 baseline + 7 adopt + 4 resume |
| 独立 head forward | 1 | 与 body-event 分开 |
| checkpoint load attempts | 4 | 含拒绝路径；不是仅成功会话 ledger 的 3 次 |
| 完整参数 fingerprint | 54 passes / 21,778,003,872 B | 实际 O(P) 扫描/复制/哈希成本；不是这些字节都由磁盘读取 |
| qualification 参数检查 | 14,518,669,248 B | 单列额外检查，不能消失于训练加速口径 |
| head clone / patch validation / snapshot | 315,700 scalars / 11 attempts / 6 attempts | 包含控制和失败分支 |

这些值由三 worker 的 work 字段重新求和，并与 COLLECTION_VERIFICATION 完全一致；原 110 B stderr 的 rocSHMEM/libnuma 警告保留，外层 exit 0，不改成零日志。CPU 起点、driver 最终 source 检查/最终 REPORT 写出、外层 supervisor、原 checkpoint 生成和转运不是同一个成本范围。记录没有同任务同质量的 BP 对照，不能用 32.224 s 宣称训练加速。[执行时序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/editing_continuation_20261228/qualify.py)；[计量结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/editing/results/COLLECTION_VERIFICATION.json)。

另有一个可定位的失败保全缺口：qualify.py 与 qualify_v2.py 的 driver 使用 subprocess.run(capture_output=True, timeout=1800)，仅在正常返回后写 stage stdout/stderr 并追加 stage wall；TimeoutExpired 被外层通用异常捕获时，没有把异常携带的已有输出和该次部分 stage wall 写入对应记录。当前三次成功运行不触发它，不推翻现有成功证据；若作为下一长期执行/完整成本门，需先把超时原输出与部分测量保留。此次只静态指出，没有实施或注入故障。

## 4. HAR 正式训练：已实现协议与开发接线，未出现正式结果

截至固定提交的非截断 encoder/results tree 只有三份 JSON：CPU 功能 QUALIFICATION、raw_ridge 开发 v1 TRAIN、raw_ridge 开发 v2 TRAIN。SOURCE_FREEZE 明确 primary_gpu_fits_started=false、test_model_scoring_performed=false；未发布 SUITE.json、SELECTIONS.json、TEST.json。这里的“未发布”仅限定已固定 Git tree；不推断其他私有目录是否正有未提交任务。[SOURCE_FREEZE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/encoder/SOURCE_FREEZE.json)；[开发证据索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/encoder/DEVELOPMENT_EVIDENCE.json)。

实际主体更新路线可以从调用点直接判定：

| arm | 实际训练路径 | 是否更新主体 |
|---|---|---|
| hcsn_full | Classifier → LinearWorkStem；cross_entropy → loss.backward() → clip_grad_norm_ → AdamW.step() | 是；完整 BP |
| hcsn_frozen_head | 主体 requires_grad_(False)、缓存特征；仅 head backward + AdamW | 否；head 仍用 BP |
| hcsn_ridge | 固定主体特征；CPU float64 Gram / RHS；每 λ 一次 numpy.linalg.solve，转换并安装 head | 否；解析线性 head |
| raw_ridge | 原 9 通道窗口的 mean/std/last，27 特征 + 截距，四次线性求解 | 无主体；解析 readout |
| GRU / Transformer / LIF | 相同训练 loop；LIF 为明确 surrogate gradient | 是；BP / surrogate BP |

来源：[models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/event_encoder_task_20261228/models.py)、[fit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/event_encoder_task_20261228/fit.py)、[headfit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/event_encoder_task_20261228/headfit.py)。HCSN HAR 模型为 9 输入、width 64、2 层、35,078 参数，主体 33,920；使用数据无关 DCT 初始化，**不是 0.1B checkpoint 的 encoder 训练**。手写线性 scan 的反向实现不改变 hcsn_full 依赖 BP 的事实。synthetic qualification 即使 ridge arm 也做一次明确标注的梯度功能检查，不能当作其正式 ridge fit 在用 BP。

预定主体训练为 15 epochs × ceil(5646 / 128) = 675 optimizer steps / fit；7 arms × seeds 0,1,2 = 21 fits。该计划不等于实际运行数。确定性 frozen / ridge 的三次 seed 重复不是三种独立学得的表征。主体/任务范围、loss 差异和非因果 Transformer 亦需保留。[协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/encoder/PROTOCOL.json)；[driver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/event_encoder_task_20261228/run_suite.py)；[选择门](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/event_encoder_task_20261228/selection.py)。

真实开发 v2 raw_ridge：seed 0，四 λ 均有 checkpoint，4 solves，0 optimizer/body-backward，selected candidate 0（λ=1e-5），validation accuracy 0.809495896834701，test_opened=false，总内部 wall 0.7520223980000083 s。这是 168 参数无主体基线的开发验证，不是 HCSN、GPU 或独立 test 成绩。v1 只保存最佳权重的旧记录仍保留；v2 补齐四份候选，没有覆盖旧成本。[v2 TRAIN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/encoder/results/cpu_pipeline_probe_raw_ridge_v2/TRAIN.json)；[v1 TRAIN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/encoder/results/cpu_pipeline_probe_raw_ridge/TRAIN.json)。

选择器实际核对工作计数、完整候选、保存 logits 对应指标、先 validation accuracy 后 CE 再 index、temperature grid、checkpoint schema / 参数变化；它明确只是本地一致性校验。MATH_SELECTION_REVIEW 保存 0 forward / 0 new fits 的 malformed-artifact 控制，不是来源认证或不可重用的 holdout owner。正式 driver 的 wall 与同步 CUDA 分阶段计时也不提供完整 CPU/能耗/生产生命周期成本；跨版本、数据可用性与真实收益仍需另行证据。

## 5. 对本任务剩余 blocker 的影响

| blocker | 本增量带来的进展 | 仍缺什么 |
|---|---|---|
| 固定主体 head adoption / cold resume | Python HCSNStem 0.1B v1 实测；v2 smoke 修复原字节解析 | 多次在线编辑、主体迁移、生产调用/授权 owner、相同最终版本的大模型资格按需要另验 |
| 不用 BP 的主体知识学习 | 有限 head 求解和 ridge 线性 head 已具体 | 可学习语义 encoder / 主体的替代算法、相同任务质量的证据；当前 hcsn_full 仍 BP |
| 有效训练速度收益 | 成本被记录且 O(P) fingerprint 未隐藏 | 等任务/等质量/含失败与验证的完整成对成本；正式 GPU 比较尚未发布 |
| 用户轨迹 → 独立有效工作 | 原数值目标和 HAR 有标签协议提供局部工程参考 | 外部 agent 真轨迹、合法来源、独立 outcome、失败计分、持续 risk/prefix、生产 reward owner |
| 大规模 cell / circuit 自组织 | 本增量不处理网络组织 | 跨 cell 表征/状态接口、当前权限与路由、全成本净收益、动态结构和长期扩张证据 |

Python HCSNStem 的上述进展、HAR task-specific encoder，以及本任务独立 research 分支的 Rust ridge / memory / circuit / direct-pair owner 是三类不同实现；不得把其中一次结果归给另一条源链，或称为本复审新实验。根代理负责的 scan/GPU、oscillation、native_exp、runtime 部分不由此报告替代。

## 保全与独立核对范围

本目录 READBACK.json：14,050 B，SHA-256 6c8c3390b050c7a9c7119bb8bff12568f1045320be5472c1fbd9cf25fb7f4180；SOURCE_INDEX.jsonl：20,114 B，SHA-256 202b432afa2a78faa91c65a30e590e1f5f44ca2b41dfa9ebf6fdb314517cf128。RETRIEVAL_PACKET.json 完整保留取得文本和目录/tree 原身份；raw/ 下保存 43 件原文件。

本轮只读核对 job 1a2bedf764c-49c7-dbe6 实际 exit 0：43 Git blobs、11 个当前 encoder freeze pins、可直接取得的 4 个 collection REPORT 摘要、54 项 0.1B 原检查、两对 SUFFIX Git 身份均通过。四个 scan/upstream 依赖 pin 不在本审阅取回集合，明确列为 scope 外；本轮也没有重新下载 0.1B checkpoint 或两个 evidence 压缩档。已发布 collection verifier 的 61 archive members / 32 chunks 是其既有执行报告，不能改称本轮重新逐成员验证。上述边界全部写入 READBACK.json。
