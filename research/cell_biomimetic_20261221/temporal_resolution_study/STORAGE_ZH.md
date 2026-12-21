# 无损存储与一条命令重建

为满足仓库 `scripts/check_blob_size.py` 的 **500 KiB（512000 字节）** gate，五份超限原始证据改为无损压缩存储。冻结源码、科学数据内容、原 SHA256、历史 manifest、正文、图和小型聚合表均未修改；没有重训或重跑 native。

## 重建命令

在仓库根目录运行；目标父目录应已存在，目标目录必须全新且位于原研究目录之外：

```bash
python research/cell_biomimetic_20261221/temporal_resolution_study/storage_v1/materialize.py --destination /workspace/scratch/82501886f443/temporal_study_materialized
```

它将源码、正文、图、小文件和解压数据一起恢复成原研究目录的完整布局，并核验**每一个原文件的长度和 SHA256**。先核分卷及完整压缩流身份，再解压到临时目录，全部通过后才将完整目录放到指定位置；不会覆盖已有目录或修改原研究。工具不调用编译器、HIA、训练入口或网络。

若默认示例目录已经存在，应换一个新目录名。重建后的原始代码仍采用旧布局，例如：

```text
temporal_study_materialized/
  SOURCE_FREEZE.json
  verify_evidence.py
  evidence_v1/inputs_and_labels.npz
  evidence_v1/per_seed_metrics.csv
  native_probe_execution_v1/evidence_v1/NATIVE_TRACE.jsonl
  calibration_followup_v1/SOURCE_FREEZE.json
  calibration_followup_v1/evidence_v1/inputs_and_labels.npz
  calibration_followup_v1/evidence_v1/per_seed_metrics.csv
  calibration_followup_v1/evidence_v1/response_operators.npz
```

需要读取大 CSV/NPZ、重画图或运行原分析脚本时，先重建，然后在重建目录内操作。已保存的 SVG/PNG、正文和聚合表在 Git 中仍可直接查看。原生重新执行脚本还依赖原仓库中的固定 artifact；本次重建与核验不运行该入口，也不另存一份 `.so`。

## 存了什么，为什么有分卷

| 原文件 | 原字节数 | 存储方式 |
| --- | ---: | --- |
| 第一轮 inputs_and_labels.npz | 895418 | 单文件 tar.xz，分 2 卷 |
| 第一轮 per_seed_metrics.csv | 876024 | 单个 `.csv.gz` |
| 校准 inputs_and_labels.npz | 1303315 | 单文件 tar.xz，分 3 卷 |
| 校准 per_seed_metrics.csv | 2124486 | 单个 `.csv.gz` |
| 校准 response_operators.npz | 555471 | 单个 `.npz.gz` |

合计仅 **8 个包文件**，每个最多 **480 KiB（491520 字节）**。NPZ 已含压缩的高熵数据，再压缩仍分别大于 gate。这里保留 NPZ 的**全部原 ZIP 字节，包括元数据**，没有拆成数组再重新生成 NPZ，所以原历史 SHA 可逐字节复核。分卷仅发生在两个完整科学数据集的压缩流上，按 manifest 的固定顺序拼接；不是新增实验分组或新的数据版本。

CSV 和 response NPZ 的外层 gzip 可直接无损恢复原文件。CSV gzip 也便于用常规工具阅读。所有压缩流、分卷、原文件和仍直接存放的小文件的长度及 SHA 均记录在 [PACKAGE_MANIFEST.json](storage_v1/PACKAGE_MANIFEST.json)。

## 原验证脚本如何运行

```bash
python research/cell_biomimetic_20261221/temporal_resolution_study/storage_v1/verify_restored.py --restored /workspace/scratch/82501886f443/temporal_study_materialized --report /workspace/scratch/82501886f443/temporal_storage_validation.json
```

报告路径也必须尚不存在。验证器先核重建目录全部原文件的 SHA 和三轮历史证据 manifest，再复制到一个临时工作目录，运行：

1. 原 `verify_evidence.py`，检查旧冻结来源、证据身份、有理数 oracle 与坐标恒等式。
2. 原 `native_probe_execution_v1/audit_trace.py`，只审计已保存的原生字节，不调用 native。
3. 原 `run_calibration.verify_freezes()`，只核两轮冻结源，不运行训练入口。

原 `verify_evidence.py` 会重写它自己的 `POSTRUN_CHECKS.json` 和证据 manifest，所以它只在一次性副本上运行。原始重建目录仍保持逐字节一致；科学数据与冻结源码不因验证而更改。

安全重建只接受 manifest 中列明的普通文件；tar 成员名称、长度和 SHA 必须精确匹配，禁止链接、绝对路径、父目录跳转及重复成员，并限制解压大小。该工具不会把归档中的可执行内容当作安装脚本运行。

`storage_v1/build_storage.py` 记录本次打包方法；它读取已有完整原文件，不会生成新数据，并拒绝覆盖已有包。正常复现只需要 materialize 命令，无须重新打包。原文件从未提交的冗余工作树位置移除前，已完成完整重建与原验证链；本次实际核验记录见 `storage_v1/VALIDATION_RESULT.json` 和 `storage_v1/STORAGE_RESULT.json`。
