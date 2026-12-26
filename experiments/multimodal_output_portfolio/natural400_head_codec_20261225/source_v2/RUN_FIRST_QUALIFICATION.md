# 唯一首次执行合同

这是 source-only 候选的运行说明，不是执行回执。首次运行须在完整 science/executor 源发布并由根代理授权之后。不得直接 import 或执行候选作“试一下”。

## 固定布局和准入

新拥有目录根下 source/ 存所有科学成员与 SOURCE_MANIFEST.json，source/execution/ 存执行器完整成员与 EXECUTOR_MANIFEST.json。声明的普通 source 根只允许精确成员和 execution/；科学子进程的 source_snapshot 只有科学清单精确成员。拒绝多余文件、目录、symlink 和错误字节。

根代理真实 Git 发布回执 JSON 必须含：

- repository: TrillionniumFoundation/hepta-private-ci
- commit: 实际完整 40 字 Git commit
- publication_verified: true
- science: {manifest_sha256, files}，files 包含 SOURCE_MANIFEST.json 本身
- executor: {manifest_sha256, files}，files 包含 EXECUTOR_MANIFEST.json 本身

每个 files 条目是完整 bytes/sha256。此说明没有替根代理填写任何“已发布”事实。

外层唯一 CLI：

    /usr/bin/python3.14 -I -S -B source/execution/supervise.py \
      --commit ACTUAL_COMMIT \
      --executor-manifest EXACT_EXECUTOR_MANIFEST_SHA256 \
      --publication ROOT_ACTUAL_PUBLICATION.json \
      --output first_qualification_v1

正常 h_process_start 的 executable 固定 /usr/bin/python3.14；argv 逐项传递而非 shell。host 使用既有授权 operator，timeout180、CPUQuota100%、MemoryMax1073741824、nice15。稳定 key 为 natural400-head-codec-25-first-29c21622-20261225-v1。输出存在立即拒绝，不换名重试；unknown 只观察原 job/key。

科学 child 由外层唯一创建，使用同实际 Python 的 -I -B，必须保留正常 site，不加 -S。四线程环境 OMP_NUM_THREADS/OPENBLAS_NUM_THREADS/MKL_NUM_THREADS/NUMEXPR_NUM_THREADS 都是1，PYTHONDONTWRITEBYTECODE=1。child 固定最低已允许 CPU 单 affinity；RLIMIT_CPU100/105s、AS1GiB、FSIZE96MiB、CORE0。完整计划写在 PROTOCOL 与 PLAN_FIXED，外层不读任何旧数据输入路径。

## 执行顺序

1. 外层验证 executor/source 精确成员与实际 publication；原字复制并保存 source/executor/publication。
2. child 验证复制后的源、actual limits 与环境锁，保存 preflight；随后才允许第一次 NumPy import。实际加载的 NumPy 文件及本进程 mapped .so 全部绑定 SHA，before/after 比较。锁不是整个操作系统的预哈希。
3. 固定模块初始化、一次 fixture build，全部 fixture/direction 原数组写入 NPZ。初始/反传使用的每次完整请求和返回均写原数组与结构 JSON。
4. 按 9 head方向 + 4实际codec + 12拒绝的固定顺序执行，任何非预定失败保存后停止，不补齐或重试剩余行。
5. 核对实际计数、返回 RESULT；最终 independently 尝试环境后验、源字后验、计数、事件索引、PROCESS、完整 FILE_MANIFEST 与 ZIP。
6. 外层核 child actual exit0、全部 25 行、实际 counts、source/环境/资源/归档，不把 inner passed 当整个作业成功。真实 operator 还必须报告 succeeded、exit0、无 timeout/cancel、logs complete/durable/no truncation；操作者保留它们与全部 stdout/stderr。

## 费用和失败保全

work105s 从 child 入口计，仅是协作门；child wait120s，外层入口deadline150s，正常 operator180s。这些不是硬实时文件系统保证。每次真实返回及错误在断言前保全；当前进程被强杀时以已有原事件为准，未知次数是 null，不填0或计划值。

记录器原 payload96MiB、4096文件、单数组16MiB；science ZIP96MiB、outer ZIP192MiB。cap 不允许删原件以凑尺寸，超限按失败保留。原 inner ZIP与全部 science 文件均纳入完整 outer ZIP，重复字节属于实际保全成本。

write_bytes/outer_support 采用既有完整写、fsync、读回、原始部分写保留及逐 ZIP 成员 SHA/CRC 验证。无共享可变 LAST 引用；每事件立即序列化成新文件，index只保留文件身份。primary error 与记录错误分开；归档失败仍返回失败，即便此前 RESULT 数值门通过。

本资格实际执行synthetic四模态codec，但没有训练更新、原自然bank、真实target、foundation encoder、QVI、Rust或HIA。instrumented wall 包含保全开销，不是模型延迟实验。首次失败必须独立修订、审阅和重新冻结后才能考虑新版本；没有自动扩预算/调容差权限。
