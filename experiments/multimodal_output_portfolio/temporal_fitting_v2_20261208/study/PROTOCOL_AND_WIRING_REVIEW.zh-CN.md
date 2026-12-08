# Temporal fitting v2：完整数值修复复现

## 1. 研究身份与当前状态

本版本完整重做原 temporal fitting v1 的 24 个训练端点；它保持原来的数学试验、公开数据、两个训练种子、所有输入掩码和自有随机流。修改的是梯度执行核的一个明确数值域，以及所有新执行、回执和检查点的版本身份。原 v1 的成功与失败档案继续保留；任何旧成功端点都不能充当 v2 人口成员。

在本文件写成时，v2 仅完成源码、纯数据流核对和 6 项合成统计合同测试。v2 的 89 次数值 API / 114 次 autograd、52 项组件测试、四原祖先资格和正式训练均尚未执行。独立的父版本 `2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a` 已在真实 Colab 通过数值核资格；该结果是本次接线的依据，不代替 v2 自己的六块资格。

原始 16 个 TEST 来源在 v1 中尚未执行。本修复保留它们，不重新挑选测试集。整个试验仍属于看过更早 DEV 后开展的探索性研究，不能改称独立确认了 NDU 或自然语义优势。

## 2. 实际阻塞与允许的数值修改

原 v1 的 chunk 027、`hepta-17-32--r2026120801--h3-u24` 在 update 0 的第 11 个掩码前向中失败；此前十个掩码已完成前向与反传，该 update 尚未执行 Adam。严格恢复原检查点、原累积梯度及原样本噪声的只读重放复现了原异常，未执行反传或更新。

实际第 29 坐标具有合法的首次穿越概率

\[
F\simeq1.4826076502506079\times10^{-17},\qquad S=1-F.
\]

精确二进制输入上的有理界证明给出 \(F<2^{-54}\)。因此 `S` 在 binary64 最近舍入中等于 1，而 \(\log S\) 仍是有限负数。旧严格内域检查把这一合法小尾部当成错误。

新核仅增加以下允许域：`0 < hit_mass <= 2**-54 and rounded_survival == 1`。对于该域的实际 survivor，使用

\[
\log S=\log(1-\exp(\log F))
\]

的小 \(F\) 数值分支 `log1p(-exp(log_hit))`。原 score 与 conditional-survivor transport 公式、六个输入参数路径、Gaussian/bridge 噪声、抽样事件和间隔末 reset 规则均保留。普通已接受域的 9 个输出和 12 个梯度按 tensor bytes 比较，不以数值相等冒充字节相等。

这不是全尾部算法。`F == 0`、其他退化概率、超出已支持范围的 survivor transport、原 near-barrier helper 的最小质量要求等仍明确拒绝。资格保留八类不支持域反例，不 clamp、不更换随机数、不重抽失败样本。`no_grad` 的原 forward-only sampler 本来就把饱和概率只作为诊断；它不计算训练 score/transport，本次保留其原字节。

证据锚点：原只读重放 `RESULTS.json` 为 `063292eee65776d13a43eafc3a0527bc5d3bcd002435089e565f13a1199de0e1`；原异常输入为 `a889000bfbb1088a014bb6ca258dc442a4e041e280e2f2874df3065cf50e67e4`；独立父核实际结果为 `f97bad74f1bcffe3b518bc03fe548b61e6d7c35e8d0ad51e8fda93a189759531`。这些证据不追认原失败为成功。

## 3. 源码接线与旧版本隔离

以完整 2b2be 数值资格源为父版本，其 66 个成员中 64 个保持原字节。只有两处显式接线 fork：

1. `sampled_hepta_core_v3.py` 把 grad-enabled Hepta kernel 的 import 指向 `sampled_hepta_torch_logmass_v4.py`，并更改 core PROFILE。所有其他 AST 保持一致。
2. `sampled_execution_contract_v3.py` 的执行快照增加新核源码 pin。原核 pin 仍保留，其他 AST 保持一致。

这两份旧文件的原字节另存 `provenance/parent_2b2be/`。原模型/状态实现从 core PROFILE 导入身份，因此实际 model config、state、core receipts 与 checkpoint execution snapshot 都属于新核 profile。没有运行时 monkeypatch，没有更换参数名称或形状。

新增 11 个 temporal v2 模块与 1 个同源数值资格入口。数值资格入口仅适配新 source/inheritance/inventory 合同，89/114 人口、参考点、容差和 byte-parity 计算保持父版本规则。

新 study schema 为 `hepta.temporal-proper-kernel-study.v2`，model/run ID 增加 `temporal-v2--`。每个训练和评估 case 增加新 `study_schema`，因此 case ID 与旧版本不同。数据 namespace、`STREAM_SCHEMA` 和种子键继续使用 v1 声明，使目标数据和噪声流保持原值。源码、协议、资格、模型快照、检查点、回执与 provider job 必须使用 v2 的新身份。

纯核对实际遍历了 14,400 个 TRAIN cases、480 个不重复 TEST cases、90 个资格/continuation cases。去除唯一新增的 `study_schema` 字段后，它们与原 v1 cases 完全相同；所有新 case ID 均不同。原 24-run 顺序、28-model 顺序、掩码、步长和种子逐一匹配。这是数据流和源码检查，不是模型计算结果。

## 4. 固定训练与评估人口

训练为四个原祖先 × 两个训练种子 × 三个条件：

| 条件 | shared 步数 | 完整 Adam updates | 每 update 掩码数 | 每掩码粒子数 | 每 run core transitions |
|---|---:|---:|---:|---:|---:|
| H1-U24 | 1 | 24 | 15 | 4 | 1,440 |
| H3-U24 | 3 | 24 | 15 | 4 | 4,320 |
| H1-U72 | 1 | 72 | 15 | 4 | 4,320 |

每次 shared 的 `dt = 0.5`。H1 与 H3 的总前向时间分别为 0.5 与 1.5。H3-U24 和 H1-U72 只匹配 core-transition 数量；它们不匹配 optimizer steps、decoder 工作或 CPU 成本。

沿用 generator-only Adam、学习率 0.001、全 generator L2 clip 5、`kernel_cv_k4` proper joint kernel 目标、完整 global-H 与 raw-emission 项。十五个掩码在相同参数下累积，完整平均后执行一步 Adam。实际 `None` 梯度保持 `None`，真实零张量仍为张量。actor 和两个 critics 全程冻结。

H1-U24 与 H1-U72 的前 24 updates 使用相同数据、噪声和初态。registry 要求其 model/buffers/execution/Adam/history 五项科学 payload 相同；run/condition 元数据本来不同，不能错误要求整个 checkpoint 文件 SHA 相同。H1-U72 后两轮重复同 24 个来源，但 update index 不同，owned RNG 流不同。

全训练人口固定为 24 runs、40 个标准 24-update 科学 chunks、960 updates、14,400 条条件任务、57,600 条粒子路径、80,640 次 core transitions。保留全部 update receipts、actual raw core gradients、真实参数变化、初末/continuation 检查点以及失败状态。

TEST 为 24 个最终端点加四个原初态，全部在 H1/H3 两种 forward schedule 下评估：28 × 2 × 16 sources × 15 masks × 4 particles。合计 13,440 条条件任务、53,760 条粒子路径和真实四模态 bundles、107,520 次 core transitions、215,040 个媒体文件。224 个固定逻辑 evaluation cohorts 各含四个来源 × 十五掩码；任何 source、模型或失败都不能成功筛选。

主指标为 proper joint kernel K4 U-statistic，负估计值保留。其余 20 个指标保留实际四模态重构、proper text、已知合成生成律的校准与有限粒子对数诊断。结构性未定义掩码保留 `None` 与精确分母。按来源聚合，使用相同 2,000 次 source bootstrap；两个训练种子分别报告，96 个配对 contrasts、2,016 个指标差异全部保留。区间是固定端点下的名义区间，不宣称训练随机性覆盖、多重检验校正或自然语义质量。

## 5. 六块同源、同 runtime 资格

| 资格块 | 固定实际工作 | 必要验收 |
|---|---|---|
| 新源数值核 | 89 API attempts；57 returns；32 expected rejects；114 autograd；684 gradient arrays | 原失败 32-vector；16 ordinary byte pairs；24 rare points；8 unsupported cases；原容差 |
| 组件 | 52 tests，0 skip；88 个实际媒体文件 | 原 37 + temporal 6 + pure analysis 6 + registry 3；真实 continuation 与 `None` 规则 |
| 原祖先 0 | H1/H3 各完整 15-mask K4 update 与同 horizon 评估 | 480 media；CP0/CP1 各 strict restore |
| 原祖先 1 | 同上 | 同上 |
| 原祖先 2 | 同上 | 同上 |
| 原祖先 3 | 同上 | 同上 |

四祖先合计 120 条训练任务、120 条评估任务、各 480 粒子路径与 960 core transitions、1,920 媒体文件。加组件为 2,008 媒体文件；数值核块不创建媒体、模型或 optimizer。组件内部额外的 forward、手工梯度 Adam fixture 和 expected-failure 检查由独立事件/测试回执计数，不能把 120 + 120 误称为包含组件的总工作量。Python return profile event 也可能来自异常 unwind，不能作为单次 API 成功证明。

六块必须绑定同一 v2 source manifest、相同协议以及同一个 18-field runtime identity。数值块使用固定 numerical protocol，其摘要再进入 temporal QUALIFIED。包含平台、CPU capability、Torch build、版本、float64 模型/default float32、intra/interop 1、deterministic flag 等字段。父版本的数值资格、原 5844 的 52 tests 和四祖先资格均不能替代本次任何一块。

严格 qualification collector 重读每块完整 inventory 与所有文件 SHA，核全部 89 点/16 byte pairs、四祖先完整 CASE receipts、checkpoint payload、Adam/history、media readback 和 16 条 restore 证据；成功后才生成新 `QUALIFIED.json`。正式训练与真实 TEST 要求当前 runtime 完全匹配该资格。只读 registry/analysis 可以在另一受控主机读完整数值文件，但它比较的是资格中保存的原执行环境，不把 collector 主机冒充科学环境。

## 6. CLI 与运输边界

所有入口使用 `python -B` 和不可变 source 路径，输出必须在 source 之外的新目录。

数值块：

```bash
PYTHONPATH=source python -B -m experiments.multimodal_output_portfolio.joint_hepta_20261029.qualify_logmass_kernel_temporal_v2 \
  --source-manifest source/TEMPORAL_V2_SOURCE_MANIFEST.json --source-sha256 SOURCE_PIN \
  --inputs inputs --protocol inputs/KERNEL_PROTOCOL.json --output kernel-qualification
```

神经组件、祖先资格和后续训练使用 `temporal_fitting_run_v2`，同样传 source/inputs，并将 `--protocol` 指向外部 `TEMPORAL_V2_PROTOCOL.json`。模式依次为 `qualification-tests`、四次 `qualification-ancestor --ancestor-index 0..3`、只读 `qualification-collect`。collector 输入如下；每个 `result_sha256` 都指向真实原始文件字节：

```json
{
  "schema": "hepta.temporal-proper-kernel-study.v2.qualification-collection",
  "source_manifest_sha256": "SOURCE_PIN",
  "protocol_sha256": "TEMPORAL_CANONICAL_PROTOCOL_PIN",
  "kernel": {"directory": "kernel-qualification", "result_sha256": "RESULTS_FILE_PIN"},
  "tests": {"directory": "component-tests", "result_sha256": "TESTS_FILE_PIN"},
  "ancestors": [
    {"ancestor": "hepta-17-32", "directory": "ancestor-0", "result_sha256": "ANCESTOR_FILE_PIN"},
    {"ancestor": "ordinary-17-32", "directory": "ancestor-1", "result_sha256": "ANCESTOR_FILE_PIN"},
    {"ancestor": "hepta-29-32", "directory": "ancestor-2", "result_sha256": "ANCESTOR_FILE_PIN"},
    {"ancestor": "ordinary-29-32", "directory": "ancestor-3", "result_sha256": "ANCESTOR_FILE_PIN"}
  ]
}
```

正式 `--mode train` 另外需要新 QUALIFIED 的路径/原文件 SHA、`--run-index`、`--start-update`、`--stop-update`。非初始 chunk 必须提供已完整成功的 `--predecessor`/SHA 和其实际 `--resume-checkpoint`。每次科学 CLI 调用至多 24 个完整 updates；默认保留 40 个独立 provider jobs，利用正常、明确归属的 same-kernel continuation 读取原前置文件。协议允许仅按资格时间与归档容量把若干完整依赖 chunks 放入一个 provider task；这不是删样本、改变科学 chunk 或允许重试。

新科学调用仍由 runtime 唯一派发，云资源优先。完整树归档、stdout/stderr、failures 与 once-claim 必须保留。任何 timeout、transport unknown 或失败都不授权重抽、成功筛选或静默复领 claim。

## 7. 明确未证明的事项

完整数值资格只证明冻结点集上的实现验收和拒绝域；它不是所有实数输入上的舍入形式证明。神经祖先资格也不证明正式训练一定不再遇到其他保留的数值拒绝。若新人口失败，必须保留它并重新分析。

本试验检验的是离散 Hepta 过程在 H1/H3 下的可学习性与已声明公开合成任务上的联合条件分布拟合。它没有训练 delivery NDU、没有自动求出 continuous-time optimal boundary、没有解决 general FBSDE，也没有验证自然语言或开放世界多模态语义。完整人口完成后才能解释效果；代码审阅、纯测试和数值核通过不能代替这些结果。
