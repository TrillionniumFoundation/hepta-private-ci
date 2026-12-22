> 公开发布副本：运维绝对路径使用占位符；逐例正确性以无损 0/1 字符串发布；完整原始运行与二进制数组保留在共享工作区。此副本没有任何 HeptaTrader 私有权重。

# WeightCode SCAN 原样复现与六项张量消融

核验日期：2026-12-21。公开基准；无 HeptaTrader 私有数据。本目录保存实际运行结果、原始日志、源码身份、参数差异的精确字节及全部固定消融结果。

## 已完成的结果与范围

固定上游提交 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，真实执行作者发布的 `centroid_meanrow_floor.py`，得到与作者记录相同的参数身份和论文指标。随后执行所有六个非空、非完整的已改张量子集，未根据结果挑选分支。

这次是**发布程序的真实重放和机制消融**。没有调用 LLM 重新发现程序，也没有训练 SCAN 模型；不能把本结果称为 Agent 自主重发现、直接编辑优于训练、或 HeptaTrader 交易收益验证。

模型是 SCAN `addprim_jump` 条件下的 803,975 参数小型 Transformer，instance `ncc5c260f`；发布 session 为 `s9be29c2c302e4daa`。完整编辑改变一行 128 维输入嵌入、一行 128 维输出权重和一个输出 bias，合计 257 个 float32 参数，占 0.0319662%。

| 固定分支 | 改变参数数 | 新组合正确 / 2,568 | 新组合 exact match | 旧命令正确 / 1,000 |
|---|---:|---:|---:|---:|
| 原模型 | 0 | 0 | 0.0000% | 996 |
| 仅嵌入 E | 128 | 0 | 0.0000% | 996 |
| 仅输出 W | 128 | 0 | 0.0000% | 996 |
| 仅输出 bias | 1 | 600 | 23.3645% | 996 |
| E + W | 256 | 0 | 0.0000% | 996 |
| E + bias | 129 | 2,044 | 79.5950% | 996 |
| W + bias | 129 | 683 | 26.5966% | 996 |
| 完整 E + W + bias | 257 | 2,563 | 99.8053% | 996 |

所有零收益分支均保留。六个子集在第一次子集评估之前由程序固定，并写入 `ablation/plan.json`；这不表示存在外部登记的 preregistration。每个子集的逐例正确性无损转存于 `ablation/per_example_correctness.json`，全部指标和前向记录在 `ablation/result.json`。

这个例子展示了表示与输出读出的交互：单改 E 或 W 不改善完整序列正确率，bias 独自只能修复部分样本，完整规则需要三处配合。该观察不能直接推论别的模型也存在相同机制。

## 评估输入暴露：必须保留的限制

发布程序自己枚举有限 SCAN 语法，在不读取测试标签的情况下对大量合法命令运行前向。我们按原程序生成完全相同的 59 维输入，并与正式评估数组作精确集合交；审计禁止调用 forward，实际新增前向为 0。

| 原程序调用组 | 前向输入行数 | 不同输入数 | 与新测试输入重叠 | 与旧测试输入重叠 |
|---|---:|---:|---:|---:|
| experience 的旧训练样本 | 64 | 64 | 0 | 0 |
| 间隔抽样的 jump 命令 | 964 | 964 | 299 | 0 |
| 替换 jump 的参考命令 | 964 | 899 | 0 | 62 |
| 全部 jump-free 间隔扫描 | 13,203 | 13,203 | 0 | 1,000 |
| 上述输入并集 | — | 14,167 | 299 | 1,000 |

所以，**299 / 2,568（11.6433%）新测试输入和全部 1,000 旧测试输入已被构造阶段前向探测**。没有发现向编辑程序提供正式测试标签；但“测试标签留出”与“测试输入从未出现”是不同条件。本复现不声称测试输入从未暴露。结果精确重现了作者协议，其中有限语法枚举提供了连续交易状态空间无法直接复制的优势。

审计结果、输入示例及脚本分别见 `input_overlap_audit.json`；原始审计脚本保留在本地证据。正式新旧测试标签只用于发布补丁之后的评估，以及固定消融的描述性分析；消融没有用于选模。

## 完整计算口径

此次公开 CPU 方法复用 desktop 上已有的经哈希核验的公共源模型和数据，因此使用本地单线程 CPU。该 NumPy 方法无需加速器，本次按研究分工复用公共缓存，避免另建 GPU 环境；这是此公开小型复现的资源选择，不改变优先 Colab/Kaggle 的方针。未上传私有 checkpoint。

| 阶段 | 顶层 forward 调用 | 输入行数 | 耗时 |
|---|---:|---:|---:|
| 官方 experience 重建 | 2 | 65 | 包含在主进程时间 |
| 原样发布编辑程序 | 10 | 15,195 | 编辑函数 144.971s；编辑子进程 145.153s；含应用补丁的 replay 145.384s |
| 原模型与完整编辑的正式评估 | 8 | 7,136 | 63.291s |
| 原样复现合计 | 20 | 22,396 | 驱动 212.307s；原生进程记录 212.464s |
| 六个子集与共享 baseline | 28 | 24,976 | 驱动 273.101s；原生进程记录 274.916s |
| 本次两个模型计算进程合计 | 48 | 47,372 | 487.380s |

`program_forward_counts.json` 和 `parent_forward_counts.json` 同时记录 `forward` 与内部 `_forward_chunk`。它们是嵌套调用，**不能把二者行数相加**。原样复现内部共记录 49 个 chunk 调用，处理的也是上述 22,396 行。消融记录 28 次顶层调用，没有另行计量内部 chunk。

所有这些计算的 LLM 调用数和梯度训练步数均为 0。这不包含作者最初发现发布程序时的 Agent 成本，亦不包含以前失败尝试的未知部分前向。这里没有“用满 30 分钟”或“连续运行 20 小时”的说法。

### 保留的失败与资源差异

旧的四线程复现汇总位于 `prior_failure/summary.json`：编辑程序在 300s 限制下被停止，worker 墙钟 304.145s，未完成正式评估。其部分模型计算量没有完整来源记录，保持 UNKNOWN，不写成零。本次给原程序 1,800s 显式上限、单线程和 8GiB 子进程内存上限，实际在 145.384s 完成。线程数、运行环境与当时主机负载都有差异，不能据此宣称一个严格控制的加速倍数。

本次首次启动另遇到已被移除的旧 venv interpreter，exit 127，模型尚未执行；随后在独立目录创建 Python 3.13.12 / NumPy 2.5.4 环境并重新启动一次。首次失败和环境恢复的原始 job 记录保留在共享工作区。原样复现和消融的正式进程均为 exit 0，stdout/stderr 完整且未截断。

## 身份和可审计证据

| 对象 | SHA-256 / 固定身份 |
|---|---|
| 上游提交 | `297c24db4b63c09a78d3552ac5f90865eaf95c9a` |
| 源参数身份 | `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc` |
| 发布编辑程序 | `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320` |
| 实际重建及作者记录的子参数身份 | `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0` |
| 正式测试数组 | `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a` |
| experience 数组 | `9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255` |

`source_identity.json` 保存运行前核验的全部 558 个上游文件的 Git blob SHA-1、SHA-256 与长度。GitHub 获取的固定树清单位于 `weightcode_source_manifest.json`。没有修改上游程序、模型 forward、测试划分或参数数组构造；额外 profiler 用 Python 的 `sys.setprofile` 记录调用。

“完全相同”指作者 `params_sha256` 规定的规范化张量字节身份相同，不是 NPZ 压缩容器文件字节相同。为便于审核而无需携带完整公开模型，`sparse_parameter_evidence.json` 包含全部 257 个改变位置的索引、形状、dtype、原值及新值的精确十六进制字节；完整公共模型保留在远端独立运行目录，可从上游固定数据下载重建。

关键文件：

- `result.json`、`replay_result.json`、`heldout_readout.json`：原样重放和完整模型评估。
- `process_summary.json`、`process_stdout.log`、`process_stderr.log`：原生进程边界、原始记录身份与仅替换运维路径的完整输出。
- `source/`：本次实际执行的发布程序、forward、官方重放及评分入口。上游许可保留在 `source/LICENSE`。
- `ablation/`：六个固定分支、逐例正确性、实际运行脚本与输出；共享 baseline 二进制预测保留在原始本地证据。
- `input_overlap_audit.json`：无需模型计算的严格输入交集审计。
- 发布包根目录 `MANIFEST.json` 覆盖全部发布文件；原始完整证据及其清单保留在共享工作区。

## 复现命令

作者源代码：[Gen-Verse/Weight-Intelligence](https://github.com/Gen-Verse/Weight-Intelligence/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)。论文：[WeightCode, arXiv:2611.25476](https://arxiv.org/abs/2611.25476)。本次实际入口调用了固定官方 `replay_session` 和 `scan_readout_arrays`，复用了已下载的公共文件；未调用新的生成式模型。

本次重放命令如下（运维路径已替换为占位符）；参数指定的 `run` 目录必须尚不存在，防止覆盖既有结果。

```bash
/path/to/scan-reproduction/venv/bin/python -u \
  /path/to/scan-reproduction/weightcode_reproduce_scan_extended.py \
  --source-root /path/to/pinned-upstream \
  --assets-root /path/to/public-scan-assets \
  --manifest /path/to/scan-reproduction/weightcode_source_manifest.json \
  --profile-wrapper /path/to/scan-reproduction/weightcode_profile_wrapper.py \
  --out /path/to/scan-reproduction/run \
  --program-wall-seconds 1800
```

消融命令：

```bash
python -u weightcode_scan_tensor_ablation.py \
  --reproduction /path/to/completed/run \
  --out /path/to/new/ablation-directory
```

在其他主机重放时，先检出固定上游提交，安装 NumPy（本次为 2.5.4），并用官方 fetch helper 下载固定公共资产。将以下代码放在该提交的 checkout 根目录执行：

```python
from pathlib import Path
from weightcode.examples import scan as E
from weightcode.data import scan as D
from weightcode.examples.fetch import checked_files, hf_files

dest = Path("public-scan-assets")
hf_files(
    [f"weights/instances/{E.INSTANCE_ID}/", *E.SESSION_PREFIXES],
    dest / "hf",
)
checked_files(
    {p: E.SCAN_RAW_URL.format(commit=D.SCAN_COMMIT, path=p) for p in D.RAW_SHA256},
    D.RAW_SHA256,
    dest / "scan",
)
```

再将上述驱动的 `--source-root` 设为完整 checkout、`--assets-root` 设为 `public-scan-assets`，使用新的输出目录即可。这里提供的是复现说明，不声称另一个平台已重跑。脚本检查固定源码、experience、正式评估数据和子模型身份；环境浮点差异可能导致参数身份不匹配，应原样报告。

## 对 Hepta 的直接启示

一处表示坐标错误可能需要与读出和阈值同时修改；局部算子正确不能替代整条任务路径的验证。先把异常行为定位到实际可编辑参数支持集，再对所有相关局部组合做预先固定的反证实验。若权重程序利用全域输入扫描，必须把这些前向和输入暴露算入预算。

此目录没有 Hepta 六个模块的因果定位结果、真实市场收益、传统训练对照，也没有多轮 Agent 自主编程的成功率。这些应由 Hepta 的独立 checkpoint 和时间留出实验给出。失败候选的恢复可保存父快照；若要撤销历史中间编辑并保留其后程序，需要重新运行依赖旧状态的后继程序，不能只减去旧 delta。

