# 独立校准与普通 replay logistic 对照

本目录保留原 raw fit、四组合选择和 owner 采纳路径，在八个新 seed × 三个相关系数上重新执行。新增独立 calibration panel，以及可见完整 episode/context 的普通线性 replay 对照。旧 24 case 和旧 seal 不变。准备代码、解析夹具或 fixture 测试不构成正式研究结果。

## 冻结设计与边界

`protocol.json` 是正式预设。源中严格校验八个 `2026122081..2026122088` seed、26 维、λ = 0.1、256 步、64/24 个 replay 标签、两个 calibration task 各 64 行，以及五个预测 arm。

26 维特征是两个已公开 context 的独立 13 维块，每块为 `[1, 6 × 2 个原始 episode 数值]`；不标准化，不加入未出现的第三 context。全部参数，包括两个 context bias，都正则化。目标是 88 行 pooled mean BCE 加 `λ ||β||²/2`；β 从零开始，步长固定为 `1 / (mean ||φ||² / 4 + λ)`。这访问了 64 个历史 warmup 标签，成本和原增量算法不同，必须作为有额外历史访问和单独成本的普通强对照报告。256 次主更新后另算一次 objective/gradient 和最终 gradient norm；这些额外计算计入账本。

每个 case 的五个 arm 都用相同的两张 Gaussian calibration panel，generator role 为 `old`、batch = 7、logical clock = 9，报告中的 semantic role 明确为 `calibration`。RNG key 为 `[seed, rho_index, task, 7, 2, 0]`，输入和标签 uniform 分别附加 stream suffix 0/1。旧 fit 数据使用 batch 0，故这些 key 独立。role 名本身不能豁免延迟；代码另核 `clock >= batch + 2`。

每个 arm 的最终 margin 仅乘一个 α ∈ [0,1]。归一化导数避免巨大 margin 的求和溢出，最多 64 次二分，遇到相邻 float64 端点即停；最终比较 `{0, 1, lo, hi}` 的稳定 BCE，同值选较小 α。α = 0 是均匀概率。这里保证的是所测 calibration panel 有显式 uniform 候选，不能推出新确认 panel 更好，也不保证任意有限动态范围下找到高相对精度最优 α。

校准后概率属于独立的研究预测 profile，**不继承 raw old-guard qualification，不声明现有 owner 已采纳该概率变换**。replay logistic 也不是七谱系的新组件。正 α 在精确算术中保持分类方向；实际指标始终使用 `margin > 0` 选类别 1、否则类别 0，包含 α = 0 和浮点下溢的 tie。

confirmation 使用原 generator role `confirmation`、batch 0、task 0/1、Gaussian/shifted-Laplace 各 64 行，物理上只在外部固定 calibration seal 后生成。当前 logical clock 为 9，不再推进训练流。Gaussian calibration 不提前打开 shifted-Laplace 标签。

主比较是 calibrated coupled8 相对 uniform 的 NLL；同时完整报告五个 arm 的 raw/calibrated NLL、error、Brier 及 uniform。10 等宽 top-confidence ECE 仅是诊断：先合并一个 seed 的三个 rho × 两 task × 两 family 的 768 行，再对八个 seed 的 ECE 等权平均。proper scores 先四 panel 等权，再三个 rho、八个 seed 等权。seed 是取样单元；24 case 或 panel 不算独立重复。没有置信界、显著性、通用任务优势或 RSI 结论。

## 三个独立命令

先由执行者发布 protocol 和完整源，复制固定源树，再正式运行。`PYTHONPATH` 应指向该固定树的 `scripts`，脚本路径必须来自同一树。三个 stage 不提供自动合并执行入口。

```bash
PYTHONPATH=/absolute/frozen/scripts python /absolute/frozen/research/seven_cell_audit_20261219/calibrated_fresh/run.py fit --protocol /absolute/frozen/research/seven_cell_audit_20261219/calibrated_fresh/protocol.json --output /absolute/fresh-output --workers 2
PYTHONPATH=/absolute/frozen/scripts python /absolute/frozen/research/seven_cell_audit_20261219/calibrated_fresh/run.py calibrate --output /absolute/fresh-output --candidate-seal-sha256 CALLER_PIN_OF_CANDIDATE_SEAL
PYTHONPATH=/absolute/frozen/scripts python /absolute/frozen/research/seven_cell_audit_20261219/calibrated_fresh/run.py confirm --output /absolute/fresh-output --candidate-seal-sha256 SAME_CANDIDATE_PIN --calibration-seal-sha256 CALLER_PIN_OF_CALIBRATION_SEAL
```

每阶段开始记录时钟，再校验协议、源、工件和恢复模型。结束时源重查，然后记录终点，最后持久化外层 seal/report；最后一份 JSON 的写盘、Python 启动和模块 import 不包含在该 stage span 内。原 raw arm 内部的旧计时保持原义，完整 fit 全阶段时钟包含 warmup、恢复前校验、baseline 和保存。并发 case/arm 的 process CPU span 不能相加；以全阶段 process clock 为准。原始 raw case 目录一经封存就不再添加线性 checkpoint。

## 工件 schema 与独立检查入口

| 工件 | 核心字段与用途 |
| --- | --- |
| `PROTOCOL.json`, `SOURCE.json` | 运行协议和所有 `hepta_cells/*.py`、`hepta_pred1/*.py`、本目录 `*.py` 及原 coupled protocol 的 SHA-256；本目录代码和测试都在源闭包中 |
| `CANDIDATE_SEAL.json` | schema `hepta.calibrated-candidates.v1`，status `FITTED_WITHOUT_CALIBRATION`；`cases` 为 24 个 `{seed,rho,raw,replay,timing}`；绑定 protocol/source；两个 later-stage generated 标记均 false |
| `raw/SEED-RHO/` | 原 `fit_case` 的完整目录与 `FIT_EVIDENCE.json`。`raw.models` 恰为 initial + 三 arm 的 candidate/selected 共七个 MEM/PRED pair；外层 `raw.fit_sha256` 固定原 seal |
| `replay/SEED-RHO/` | `PARAMETERS.npz` 仅含 float64 `beta[26]`；`MODEL.json` 含 specification、原 warmup/train 的哈希及模型 identity；`FIT.json` 含训练 trace、访问历史、成本与 timing；独立 `FIT_EVIDENCE.json` |
| `calibration/SEED-RHO/` | `panels/calibration-task0.npz` 和 task1，以及 `INDEX.json`；`MARGINS.npz` 为 `labels[128]` 与五个 arm 的 margin；`CALIBRATION.json` 含 `parameters[arm]` 的 α、归一化导数 trace、端点及所有候选 loss，身份、RNG key、clock、cost；独立 `FIT_EVIDENCE.json` |
| `CALIBRATION_SEAL.json` | schema `hepta.calibration-seal.v1`，status `CALIBRATED_WITHOUT_CONFIRMATION`；绑定外部 candidate pin、protocol/source 以及所有 24 个 calibration 记录和各自 `fit_sha256` |
| `confirmation/SEED-RHO/` | 四张实际 confirmation panel；`PREDICTIONS.npz` 按 task 再 family 排列，共 256 行，含 `labels,tasks,families,uniform,raw_ARM,calibrated_ARM`；`RESULT.json` 含四 panel 分项、case 均值、profile identity、cost、clock；独立 `FIT_EVIDENCE.json` |
| 顶层 `RESULT.json` | schema `hepta.calibrated-result.v1`，status `CONFIRMED`；绑定两个外部 seal；完整 case、`by_seed`、`mean_scores`、`uniform`、`mean_deltas`、各 seed 正负/持平数、全部 α；ECE bins 仅在各 seed 下；各阶段成本和真实时钟 |

calibration 和 confirmation 都先完整恢复所有 24 case 的七个 raw model pair（含 Adam 状态检查）和一个 replay model，然后才生成该阶段第一个标签。confirmation 另先验证所有 24 个 calibration 工件、α 范围和模型 identity。stage 目录只允许新建；错误保留 `FAILED_STAGE.json`，不会自动重启或覆盖结果。

## 成本解释

保留原算法已经记录的 dense MAC、owner 工作与各 arm 开销。新算法单独记录：26 维特征构造的行数/复制和初始化槽位，所有线性前向/梯度/L2/norm 的 dense MAC，全部 optimizer 主步、标签行访问、归一化导数/候选 BCE、概率与指标、ECE bin 算术、聚合与 α 缩放的标量操作计数。每次新增 raw model forward、linear forward、checkpoint 恢复、panel 生成都记调用数/行数；验证文件和 checkpoint 记字节数。

这些是**明确数学算法级别的计数**，不是机器指令或硬件 FLOP。复用模型内部未插桩的非线性算术、数组 shape/finite 校验、PRNG 内部、Python 调度、散列和压缩不伪装成已精确逐标量计量；它们包含在实际全阶段时钟和相应调用/字节计数内。reserved dense MAC 与 completed dense MAC 不能相加当执行量。所有 negative/HOLD 结果继续保留，不用 padding 制造等预算。

## 本地测试

`test_calibration_core.py` 验证解析梯度、特征、正则下降、α 的端点/内点/巨大 margin、tie 与 ECE。`test_study_stages.py` 只使用独立 seed 82581 的临时单 case，明确隔离严格正式 protocol loader，分冷进程走真实 fit → calibration → confirmation；该 fixture 不进入正式八 seed 结果。正式 loader 仍只接受已冻结八 seed 设计。此前的 20 + 2 与 coupled 12 个测试不因本新增研究目录而重复运行。
