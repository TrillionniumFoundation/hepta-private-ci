# WeightCode SCAN 官方程序精确重放 — 2026-12-21

事件：`wsp0b80-weightcode-scan-20261221-r1`。本次完成一次官方固定程序执行，子模型参数hash和完整公开测试结果均与作者记录一致；独立的保存delta重组检查也通过。

这是对已公开程序的复现。没有重新调用LLM发现编辑，没有训练新模型，也没有把结果归入Hepta checkpoint质量提升。官方测试及预期结果在执行前已公开。

## 结果

| 项目 | 原模型 | 编辑后 |
|---|---:|---:|
| 2,568条新jump组合命令，exact match | 0 / 2,568 | 2,563 / 2,568（99.8053%） |
| 1,000条旧命令，exact match | 996 / 1,000 | 996 / 1,000 |
| 旧命令新增修复 / 新增破坏 | — | 0 / 0 |

改变257 / 803,975个参数：`tok_emb.weight` 128项、`head.weight` 128项、`head.bias` 1项。子模型语义hash为：

`6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`

原始结果保存在 `evidence/official_result.json`；独立FP64加delta后FP32写回的参数身份核验见 `evidence/independent_identity_audit.json`。首次额外审计曾将delta的语义hash误当成NPZ文件hash比较，已根据官方定义修正，并完整保留失败审计记录；未重复执行编辑程序或模型forward。

## 实测成本和计数口径

| 阶段 | Wall秒 | User CPU秒 | System CPU秒 |
|---|---:|---:|---:|
| 固定源码clone | 5.298 | 0.245 | 0.203 |
| 输入下载及校验 | 131.834 | 0.564 | 0.217 |
| 锁定NumPy环境准备 | 6.465 | 0.563 | 0.325 |
| 完整官方重放及测试 | 313.527 | 904.889 | 37.350 |

官方程序内部update为238.197秒；完整重放峰值RSS为546,184 KiB（约533.4 MiB）。本实验使用CPU、4个BLAS线程、Python 3.12.16、锁定的NumPy 2.5.4。上游`.python-version`建议3.14，而项目声明允许>=3.12；本次没有下载解释器。官方程序执行器为hash核验后的`UnisolatedRunner`，不是bubblewrap沙盒。

一次候选程序执行，零LLM API调用，零梯度步骤。这些数字仅指重放程序，不表示整个研究对话没有Agent推理成本。没有测量电量或整个研究流程的token成本，不能报告总成本为零。

按冻结源码和数组尺寸重建，完整执行涉及20次forward、22,396次输入行求值：证据复核2次/65行、编辑10次/15,195行、测试8次/7,136行。该账本是静态重建而非插桩实测。原程序访问旧样本标签用于诊断，最终delta由权重、布局和无标签语法命令的margin决定；它绝非没有数据和forward。

## 文件和可重放身份

`provenance.json`固定代码commit、HF数据revision、SCAN源码commit及程序/测试/子模型hash。`upstream_lock/`保留当次依赖文件与上游许可证。`code/run_official_scan.py`是本次实际使用的原始launcher，保留了当时绝对路径；`code/replay_portable.py`只把路径与新事件identity改为参数，便于其他机器重放。可移植适配本身只做过语法/CLI检查，没有为了验证包装重复跑模型。

模型、数据、delta二进制、虚拟环境、上游`.git`均未包含。全部输入可以从固定revision重新取得。`evidence/`保留原始回执与完整分数。`analysis/`说明公式、保持条件、数据访问范围及Hepta适用边界。

## 在独立目录重放

需要可用的Python>=3.12和uv。使用新的输出目录和事件identity；launcher拒绝覆盖已有运行。以下命令在本提交目录执行，将工作文件写到自行选择的独立位置。

```bash
TASK_WORK=/tmp/weightcode-scan-new-replay
mkdir -p "$TASK_WORK/upstream"
git -C "$TASK_WORK/upstream" init
git -C "$TASK_WORK/upstream" remote add origin https://github.com/Gen-Verse/Weight-Intelligence.git
git -C "$TASK_WORK/upstream" fetch --depth 1 origin 297c24db4b63c09a78d3552ac5f90865eaf95c9a
git -C "$TASK_WORK/upstream" checkout --detach FETCH_HEAD
uv sync --project "$TASK_WORK/upstream" --locked --python python3.12 --no-dev --no-install-project
python code/replay_portable.py \
  --upstream "$TASK_WORK/upstream" \
  --out "$TASK_WORK/output" \
  --evidence "$TASK_WORK/evidence" \
  --identity independent-weightcode-scan-replay-001
```

下载由官方固定revision和SHA256校验逻辑执行。该便携命令的计时包含没有缓存时的数据下载；本次记录则将下载预先分账。外部机器应根据自己的结果目录运行`code/audit_replay_identity.py`，不要把本次回执复制为新结果。

## 本事件没有解决的问题

这里没有新增传统训练对照、跨seed迁移、Hepta权重实验或新编辑器成功率估计。单例重放成功不说明任意模型都能自动定位/修复，也不说明直接编辑普遍优于训练。此前已曝光的Hepta测试不能因为本例成功而重新用于选编辑。

来源：[官方仓库](https://github.com/Gen-Verse/Weight-Intelligence/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)、[固定HF数据](https://huggingface.co/datasets/Boom5426/WeightCode/tree/4c27541829737b8a4c438634d12792043409706d)、[论文](https://arxiv.org/abs/2611.25476)。
