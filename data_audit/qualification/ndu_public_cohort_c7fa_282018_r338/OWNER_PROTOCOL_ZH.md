# Public cohort 唯一 owner：源码冻结协议

## 状态与唯一请求

本件仅为 `SOURCE_ONLY_AST_AND_SAVED_JSON`。构建器只解析已保存的 JSON、核对完整字节身份、计算封闭常量表达式并做 AST 语法审阅。没有导入科学候选、Torch、NumPy 或模型，没有运行模型、训练、科学参考程序或 H，没有读取本地 16 个私有特征文件，也没有更新普通 Git ref。

唯一未来派发者是 `/root`。请求位于 `H_REQUEST.public.json`；`host=rog`，`idempotency_key=ndu-public-cohort-c7fa-282018-v1`，目标目录 `/home/qian-qi/ndu-public-cohort-c7fa-282018-v1`，根目录 create-only。存在同名目录、同 key 的既有作业或不明 start 回执时，不能通过换 key、换目录、清空目录或第二次启动绕开。实际作业若开始，所有 status/wait/read 必须追踪该原始 H 标识。

解释器固定为已接受的 `/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python`。H 使用 1800 秒、2 GiB、CPU 100%、nice 15；科学自身 1680 秒。外层继续原 owner 的 1700 秒单 child 观察门、1740 秒绝对观察门和 1775 秒最终收口门。超时首先记录未完成前缀；原 H 进程组仍是监督者。没有另开进程组、手工信号、重试、warmup、安装或环境修复。

## 不变的科学任务

所有 13 个运行源码、`SOURCE_FREEZE.json` 和 `DATA_FREEZE.json` 均与已接受的 `dbc2a0730e53be1154b5d7863a396b745eaeaeda` 逐字相同。源码冻结文件为 6620 B / `6e7405ba960cc96b468e463ffe5047a8b8934923d353ab2150b01383cf6fbe56`。没有把 decoder cache、终层概率 fold、额外种子或追加训练混入 cohort 任务。

固定设计为 D768/W12，2 seeds × 3 arms × 32 updates；三臂依次是 `cohort_ndu`、`cohort_risk_neutral`、`row_first_ndu`。预设成功路径为 6 次模型初始化、200 次 forward、192 次 backward、192 次更新。公共输入只有模态 cue 与固定模板；8 个训练隐藏世界的均匀条件律只在 assessor 中进入。这里是显式粗化后新受控任务，不是原 natural768 全特征条件律，也不用于宣称非退化人口条件律已识别、全部参数方向可识别或任何性能优势。

## stdin 与旧 ROG 特征复制

stdin 仅含上述 13 源码和两份 freeze，共 15 个 UTF-8 文件。其完整序列化长度是 249829 B；解码后的 15 文件合计 231491 B。拒绝其他编码，因而没有 base64 特征或本地特征 words。DATA_FREEZE 中的来源定位符和哈希是继承的身份元数据。

未来 H 的外层在新 root 内部署源码后，从旧 ROG 路径 `/home/qian-qi/ndu-natural-fixed-c7fa-282018-v1/inputs/features` 只读复制 `context_00.f32le` 至 `context_15.f32le`，总计 196608 B。每个源文件须满足三层身份约束：DATA_FREEZE 的 bytes/SHA256；原 natural 成功 OUTER_RESULT 中已保存的完整物理 metadata 与哈希；单次读取的 lstat/open/fstat/end-lstat 稳定性。读用 O_RDONLY|O_NOFOLLOW，要求 regular file 和单链接，不解析浮点数。

对每个文件，顺序固定为旧源全文核读 → create-only 写新目标并 fsync/close → 新目标全文 readback → 旧源再次全文核读。全部复制完成后，新域的 31 个输入文件（15 个 stdin 文件加 16 个特征）在 child 前后全文核对。旧源 16 文件在 child 后再次核读，并要求仍等于原 natural 的完整身份。所有旧源路径只进入读函数，不进入写函数。新 root 为 0700，创建文件为 0600；“只读源域”指运行代码对这些输入的只读使用和前后身份约束，并非声称文件在内核层不可由拥有者改写。

独立 `FEATURE_COPY_PREFIX.json` 保留每个已完成、当前失败以及尚未处理文件的状态、完整写入回执、读字节前缀/哈希和首错。部分复制失败不继续启动 child，不删除任何已创建前缀。

## 原 runtime 七项绑定

七项完全来自保存的 original natural OUTER_RESULT.runtime_before：PREPARE、NumPy 两文件、Torch 两文件、venv Python 符号链接和解析后的系统 Python 文件。构建时核对该保存结果的 before/after 相等；未来 owner 的 runtime_before 和 runtime_after 均必须与这七个原身份相等。PREPARE 内的解释器与四模块 pins、实际 sys.executable 和 Python 3.12.3 也由原 guard 再次检查。这里沿用原环境的局部资格，未声称七文件覆盖了操作系统或全部依赖。

外层只导入 stdlib。部署后才通过原单 child `Popen` 以全新解释器执行 `-B -s -m public_cohort.run`。其 cwd 和 PYTHONPATH 都指向已部署的新 source。外层不 runpy/import 科学文件；因此不存在让同一解释器先将尚未存在的 source 目录缓存、再加载候选的控制流程。本件没有用科学执行证明任何导入结果。

## 完整输出接受条件

原单 child 监控函数、双流保存逻辑、首错规则和清理规则保持原字节结构的 AST 不变。stdout 上限 16384 B、stderr 上限 65536 B；任何溢出都记录已保存前缀与溢出数并拒绝。正常接受必须具有 child returncode 0、两流 EOF/close、无主错与清理错以及完整科学结果。

所有 result 目录成员先做物理扫描、完整 bytes/SHA256/metadata 读取并建立索引，再做语义接受；文件名上限 1600，单文件上限 8 MiB。目录扫描进度、当前文件读取前缀和已知未验证文件名保留。`ARTIFACT_INDEX.json.complete` 只表示完整物理扫描，`candidate_complete` 单列科学语义；负面或失败结果不因未通过语义接受而删除物理前缀。

RUN_RESULT 必须具有正确 schema/profile，`scientific_entry_attempted=true`，全部冻结 exact counters 同时与结果声明和实际 budget.counts 相等，13 源码 final identity 相等，特征 final identity 标志成立；六 arm 必须按 seed×arm 固定顺序全部完成 32 更新。child stdout 的最终 counts 必须只比 RUN_RESULT 快照多出写 RUN_RESULT 本身的 failure_output_bytes，且其最终结果文件 pin 与物理文件一致。

本任务特有的两个 postcondition 已从旧 owner 修正：

1. baseline 核 `budget.counts.baseline_squared_error_cells=49152`，并核 `mean_feature_baseline.prediction_file`，不再索取旧任务的 `evaluation_squared_error_cells` 字段。baseline JSON 必须等于 RUN_RESULT 内保存的 baseline；其 24576 B 二进制和四模态 slice pins、顺序、shape、offset 全部对应。
2. 完整 `.f64le` 集合必须为 8 个模型 checkpoint 加 `MEAN_FEATURE_BASELINE.f64le`，共 9 文件。模型 manifest schema 固定 `ndu.public-cohort.parameters.v1`；共享初始名为 `s2801-shared-initial`、`s2802-shared-initial`。每 checkpoint 29 tensors、1008944 B，8 件合计 8071552 B；manifest 的 dtype/shape/offset/连续覆盖和文件身份全部检查。baseline 另加 24576 B。

## 资源与失败边界

科学 normal/failure caps 为 112/16 MiB；静态常规产物上界 67467648 B。owner 另预留 3 MiB 写盘，逐项最大写预约合计 2426947 B；源码与特征复制、七项环境前后身份、最大产物扫描及最终回执核读共预留 174203800 B，低于 256 MiB 外层读限。基线二进制 slice 核验使用已收集的同一字节串，没有额外读取原特征或重做预测。

这些是冻结源码的静态预算，不是实测峰值 RSS、耗时、完整 CPU 指令成本或成功保证。H 硬终止、磁盘完全不可写等故障只能留下终止前实际成功写出的前缀；协议不会用缺失数据填补结果。已创建 root 内保存 OUTER_INTENT、child intent/logs、复制前缀、artifact index 和最终 receipt；若根尚未建立即失败，则 stdout 带完整 predeployment_failure_report，且不触碰同名旧目录。

## 首次派发与回收顺序

Root 完整回读该 workflow、H 请求和静态检查并完成准入后，才可用请求中的固定字段派发一次。此文不构成已派发回执。收到原始 H 标识后先保存原 start 原响应，再追踪同标识的 status/wait。stdout/stderr 必须按独立 offsets 连续回收至双 EOF；任何分页版本、偏移或 chunk hash 不一致均保留原返回并拒绝拼接。

从原 owner stdout/OUTER_RESULT/ARTIFACT_INDEX 取得路径和 pins，按固定版本完整读回索引、科学 RUN_RESULT、全部输出和 9 个 f64le。成功与失败都保存原件、请求、环境/源码 before-after、复制前缀和完整日志。科学结论必须依据这次实际保存结果另行审阅；本 SOURCE_ONLY 检查不能替代实际执行资格，也不能把历史作者回执当作本次新执行。
