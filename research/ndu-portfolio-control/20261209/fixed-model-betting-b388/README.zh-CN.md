# 独立后选择强确认：五个原始完整模型，四个风险假设

## 状态

这是原八臂结果已经观察之后新登记的确认源。所有四比较和五原始完整 checkpoint 已明确；本源码没有执行新的科学确认。`COMPONENTS.json` 为零模型、零路径、零新科学随机的组件结果。真实冻结与新 OS 随机必须由执行方按完整源清单和正式授权另行运行。

## 核心身份

- 原训练源：`cb5cefaf269814ce595b644c35b9da1a3272965960ed5bb040b2a013309f130d`。
- 原 CV-v5 源：`13b9de4dce9e297a264d1725526b26d3c7e8422f41949af061dc8c9fcb3705e3`。
- 原 numerical-v5 父源：`a48728f2f56c1599d4b5f312a7cc62d1809a296a7d39e1fd96bd3bf50093799e`。
- 原 unchanged betting 包清单：`d6e556f2e622cf66dcfe7d00d5be5bcc982fe9249c31cb0c8ffec86db6ddc8d2`。
- `ORIGINAL_MODELS.json` 与十份原小回执列出五完整模型/Adam payload 的精确 SHA、bytes、张量树与已执行前缀。模型为祖先、raw/CV × 两个原 seed 的四个 `1e-4` 端点。

唯一四假设为 CV701−祖先、CV702−祖先、CV701−raw701、CV702−raw702。每项 α=1/80、固定 λ=1/3、资本阈值80，总族 α=.05。所有统计量来自新完整交付的实际模态，使用原生有理区间与 Q64 向下资本。完整证明、失败语义和范围见 `PROOF_AND_INTERFACE.zh-CN.md`。

## 分片、成本与平台

最大 82 片、2048 blocks、40960 路径；每片最多 25 blocks/500 路径，同片最多四 worker。所有五模型与四比较一直保留；只在完整片边界且四项均已曾越界时提前停止未来片。不得更改资本、种子、预算、假设或观察次序。

原四 worker 的 4320 路径确认耗时 231.31 秒，线性外推本次约 36.6 分钟仅是纯路径基线；新 kernel 有理区间、全文件复核、加载、归档与资源变化另计。原风险人口的理想输入权重下，预计完整 2048 blocks 约 197973 次逻辑原生区间求值，实际次数逐 block 记录。独立分析会再次重算这些区间，不增加神经路径。

原始五 payload 合计 **109306880 bytes**，高于 Kaggle 64 MiB 私有输入 cap。不得压缩换名绕过该 cap，不公开模型或把私有权重嵌入源码。保留正式云准入失败和容量事实，使用已获授权的私有 Linux 环境，或另有明确合法的完整输入契约。本次原始输出预计数十 GB，应预留至少 100 GiB、逐片保留并归档全部 raw；不能只收有利摘要。

同环境原 numerical-v5 资格必须完整通过。五份 payload 必须由原 `Experiment.restore` 恢复；跨后端 Adam 默认字段若导致严格 hash 不同，按失败停止，不能放宽 guard 或换模型重新开始本族。

## 接口顺序

执行前准备 `CHECKPOINT_MAP.json`：五个 endpoint 名分别映射原始完整 `.pt` 的绝对、非软链路径。其身份由 `ORIGINAL_MODELS.json` 固定。此映射不允许只提供模型权重导出。

```bash
python -B components.py --output /absolute/new/components.json
python -B freeze.py \
  --source /absolute/numerical-v5-parent \
  --cv-source /absolute/cv-v5-source \
  --training-source /absolute/original-training-source \
  --ancestors /absolute/ancestor-inputs \
  --data /absolute/original-qualification-data \
  --qualification /absolute/same-environment-complete-cv-v5-qualification \
  --checkpoints /absolute/CHECKPOINT_MAP.json \
  --output /absolute/new/freeze
python -B run.py --freeze /absolute/new/freeze \
  --job-id CONFIRMATION/shard-000 --output /absolute/new/shard-000
python -B run.py --freeze /absolute/new/freeze \
  --job-id CONFIRMATION/shard-001 --predecessor /absolute/new/shard-000 \
  --output /absolute/new/shard-001
python -B analyze.py --freeze /absolute/new/freeze \
  --blocks /absolute/BLOCK_MAP.json --output /absolute/new/analysis
```

上述命令只说明接口，不是本次科学执行回执。调度器必须读取前片的原 `stop_further_shards`；失败或停止后不得发送后片。`BLOCK_MAP.json` 映射实际尝试的连续 `CONFIRMATION/shard-NNN` 原件目录；全部原始 receipt、资本链、媒体、完整模型路径输出与 failed prefix 保留。科学源、输入、旧片、冻结目录、新输出必须互不覆盖。全过程 `-B` 禁止写入源码 pycache。

冻结有五个真实模型恢复而没有新输出；每个 worker 仍从原完整 payload 恢复同五模型，保持模型、buffers、Adam、全部梯度状态不变。代码不调用 autograd、optimizer.step 或 clipping。原 55 个 generator `requires_grad` 仍保留以保持已资格前向路径，而不是意味着本研究训练这些参数。

最终分析从实际保留媒体重算原 kernel 有理区间，并逐 block 复算四资本。模型选择已使用旧探索结果，这一点不会因新源登记变成“未看过旧结果”；新创新只能确认这些已固定选择在原有限人口上的声明，不能代替自然数据泛化和全局 NDU 训练闭合。
