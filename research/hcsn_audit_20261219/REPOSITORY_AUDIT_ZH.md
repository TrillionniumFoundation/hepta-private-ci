# HCSN 当前仓库、研究实现与产品接线审计

日期：2026-12-19。主线固定在 [`45f4d808197b04a6a68ba4b2ac3d6f0c80944573`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/45f4d808197b04a6a68ba4b2ac3d6f0c80944573)，tree `4a1d67ec7de0c76cc397ceb4a740cfb01ff53fd8`。本次读到的最新 HCSN 研究基线为 [`d6bb277d16ff65ca9af6e193a53b8b6387b49552`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d6bb277d16ff65ca9af6e193a53b8b6387b49552)。本文区分两者，不用主线缺少某项代码推断研究分支也不存在。

## 1. 结论

**HCSN 已有可运行的数学、数值、BP 和窄任务推理实现。最新研究也已有完整密度/不应期流状态、因果两群体耦合、可微共享核，以及实际 T4 与 HIA 运算记录。当前还没有证据把这些能力合并认定为主线默认的全模态可训练网络，或认定其全网无 BP 学习、同质量训练成本和任务质量普遍优于现代基线。**

本轮确认的主要工程阻碍是模型族、时间插值、学习规则、训练 worker、发布和运行时加载之间的契约接续。并非没有模型文件或开发文档。所审数值源码与现有检查器中，本轮未确认一个可独立复现的新核心算术缺陷；没有为了产生修复而把受约束的研究实现误报成通用实现错误。

## 2. 全仓覆盖及其实际含义

对上述主线全部 tracked blob 读取本地 bytes，按 Git blob 格式重新计算 SHA-1 与 tree 中的对象身份比较，同时计算 SHA-256、文本类型、行数、主题定位和顶层文件数。检查不输出文件正文，也不访问运行凭据。结果如下。

| 项目 | 本轮实测 |
|---|---:|
| tracked blob / 完成内容读取 | 12,595 / 12,595 |
| 总字节 | 176,183,843 |
| UTF-8 且不含 NUL 的文本 | 12,349 |
| 文本行数 | 3,480,317 |
| 二进制或非 UTF-8 | 246 |
| 读取错误 / Git blob 身份不符 | 0 / 0 |
| `codex-rs` 文件 | 10,376 |
| `qualification` / `tools` / `docs` 文件 | 689 / 489 / 244 |
| `scripts` / `.github` 文件 | 190 / 159 |
| 主线 `experiments` / `research` 文件 | 37 / 8 |
| `codex-rs/hepta-*` Cargo packages | 49 |
| 枚举远端 branch heads | 5,832 |
| 名称含 `hcsn` 的 heads | 240 |

主线后缀统计包括 Rust 6,881、Python 532、JSON 859、Markdown 621、TypeScript 714。主线没有 `.hia` 后缀文件；最新研究调用外部 HIA 服务的实际记录仍然存在，不能由后缀统计否认那些执行。

**全 blob 身份和内容扫描是全仓定位的覆盖证据，不等于逐行理解 348 万行、不等于逐分支审完 5,832 条历史，也不等于全仓安全审计或完整 CI 通过。** 定向语义审阅覆盖下节列出的 HCSN 数值实现、clock、冻结特征编辑、artifact 发布、Agentd 加载/推理、任务调度和共享多模态接口；其他区域只计入内容身份扫描。根 `AGENTS.md` 已读取。

完整紧凑清单的 gzip bytes 为 469,481，SHA-256 为 `a7e119f8f8bf27c4cd9a716e2a6c6f7880743756096377c1ff6f3c034c7bc228`。它保留全部路径、Git blob SHA-1、bytes、mode 和文本判定，以及本轮汇总。

### 主线较上轮记录的增量

GitHub compare 核对 [`14454b96...45f4d808`](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7...45f4d808197b04a6a68ba4b2ac3d6f0c80944573) 为 ahead 14、behind 0，merge base 等于旧端点。净变化仅四个 `hepta-infer-worker-host` 文件：

| 文件 | 新增 / 删除 |
|---|---:|
| `src/model_worker.rs` | 7 / 3 |
| `src/model_worker_batch.rs` | 25 / 2 |
| `src/model_worker_shared_v2.rs` | 11 / 3 |
| `src/model_worker_tests.rs` | 30 / 1 |

合计 +73/-9，涉及 worker 模型驻留观察；该差分没有改变 HCSN 数学子树、学习规则或产品加载接口。14 是新增可达提交数，不能写成 14 个修改文件。

## 3. 主线真实实现及接线

| 模块 | 已实现的行为 | 当前范围与缺口 |
|---|---|---|
| [`hcsn_pen_phase.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | `HCSNPD01`，24 cells、8 个 x/y 点、10 类 logits；解析 hit/reset、连续 phase 读出；严格格式与内容 digest 检查 | 固定 PenDigits 输入和固定 `dt=0.2`；每次预测从零状态开始；不是任意长时序、一般 polygon boundary 或全模态生成模型 |
| [`hcsn_qvi.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/src/hcsn_qvi.rs) | `HCSNQ001`，166 参数、8 cells、40 active bins、8 refractory-age bins，旧边界同步通信，概率质量及 escape ledger，CPU f64 推理 | 文件明确 research-only；模型常数/网格/时间步固定；只接受 5 维外部归一化特征，最多 16,384 步；没有相应 Agentd 产品 loader |
| [`hcsn_pen_model.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) | 从已发布模型与当前 Replay 来源加载 PD01；预测前复核来源、manifest、registry 和 normalization；运行真实 24-cell 算法 | 支持的是 PD01。QVI 与最新 moving-boundary 张量模型不能伪装成 10,664-byte PD01；同名 HCSN 不代表格式或数值语义相同 |
| [`shared_terminal_runtime.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) | `LoadPenPhase` / `PredictPenPhase` 实际接到 owner 的 load/predict 方法 | 这是可指出的执行调用链；存在调用链不等于本轮观察到一个已部署服务或生产采用 |
| [`continuous_time.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/src/continuous_time.rs) | 单调微秒 clock、区间/批次 planner、checkpoint 摘要恢复、状态提交 | 它不是数值 kernel。V1 明确左端采样与区间内零阶保持 boundary；连续 polygon 插值应使用独立新 profile |
| [`weight_edit.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/src/weight_edit.rs) | 冻结特征 affine head 的最小范数精确约束编译；两次重正交 row QR；rank、残差、L2 检查 | 求解的是所给行的 `A delta^T=R`；不是通用全网训练，也不是保护整个分布。全仓非测试调用搜索未发现该编译函数的产品消费点 |
| [`hcsn_shadow_readout.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) | 七个冻结流特征上的只读 ridge-head qualification，区分 legacy initial-active risk 与 physical full-population risk | 不生成特征、不训练流、不自动采用 candidate。不能将已存在的 readout API 记成表示学习已闭合 |
| [`hcsn_candidate.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs) | 绑定 admitted job、worker outcome、模型 bytes、manifest、梯度与 receipt；准备并经 owner 发布 | 仅接受 `TaskLossBackpropagation`，要求正 optimizer steps 和完整参数/细胞梯度覆盖。全仓非测试调用搜索没有发现 `prepare_hcsn_publication_v1` 的执行 caller |
| [`hcsn_job.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-automation/src/hcsn_job.rs)、`hcsn_taskflow.rs` | Start/status/cancel 的 identity、状态、receipt 和 TaskFlow adapter | 主线非测试代码未找到 `HcsnSupervisor` 的具体实现。这一 trait 和调度 adapter 不能单独证明真实训练 worker 已经接上 |
| [`multimodal_stem.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/src/multimodal_stem.rs)、`shared_encoder.rs` | 每模态有界 Q24 affine projector、缺失 mask、来源摘要；一次 encoder forward 结果供多个 cell 共享 | 输入是既有特征。它们不是从原始文本/音频/图像/视频学习并生成全模态输出的完整基础模型 |

调用搜索覆盖主线 `codex-rs`、`tools`、`qualification`、`research` 中非测试源文件。搜索结果用于确认当前可见调用点，不排除仓库外部署代码；这里没有把外部未检查的可能实现认定为不存在。

### 两套模型的实验不能混用

[`HCSNQ001 fixture README`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md) 明确保留的是 1,495 个 development 样本、raw 与 anchored-folded 两个训练结果，分别 1,135/1,495 与 1,357/1,495 正确；这些是历史保存记录，非本轮新训练、非官方 test。数值回归不含 Agentd consumer/worker binding。

PD01 的固定输入只有 8 个选取的 UCI test rows 用于 native parity 回归；其记录还明确 CPU scalar 与 Torch 在 class tie 附近存在差异。该回归覆盖不能代替全模型独立效果确认。上述记录说明仓库有真实已训练模型及数值迁移工作，也说明“有 golden test”不能自动变成全模态优越性结论。

## 4. 最新研究前沿：本轮实际复核了什么

已读 [`continuation README`](../hcsn_continuation_20261218/README.md)、[`BLOCKERS_ZH.md`](../hcsn_continuation_20261218/BLOCKERS_ZH.md)、[`moving-boundary README`](../hcsn_moving_boundary_20261218/README.md)、[`INTEGRATION_PROFILE.json`](../hcsn_moving_boundary_20261218/INTEGRATION_PROFILE.json) 和 HIA/T4 原始结果检查器。研究存在的完整 density/queue、causal BP、affine-renewal 理论不因主线尚未接入而消失。

本轮重新执行三个**读取已保存原始记录的检查器**，不重新分配 GPU、不重复科学实验：

| 保存证据检查器 | 本轮返回 | 能支持的结论 |
|---|---|---|
| `native/verify_native.py` | exit 0；330 案例：324 returns、6 traps；前向 L1 误差 `5.75585753219562e-8`，real-state VJP Linf 误差 `5.804023328537711e-10` | 已保存 HIA 标量 Q31 MAC 返回、输入链和精确有理数误差界一致 |
| `native/verify_cloud.py` | exit 0；44 数值记录和6计时记录；最大梯度差 `1.0658141036401503e-14`、最大值差 `3.9968028886505635e-15` | 原 T4/CPU 数组与保存 oracle、协议、产物身份和单次提交/释放记录一致 |
| `native/verify_factorized.py` | exit 0；133 全部记录；最大梯度差 `1.0880185641326534e-14`、最大值差 `3.9968028886505635e-15` | 共享核与 dense 实现、暖态、分块、所有保存参数梯度、时间与显存统计一致 |

两次 T4 实验支持的主要结果是可执行的前/反向以及 batch 和共享核的资源效应。第一次 batch=1 时 T4 比一线程 CPU 慢，batch=32 时相对该 CPU 实现更快。第二次共享核的六组时间比接近 1，主要效果是保存图和峰值显存减少。这些结果没有直接比较 Transformer/SNN 的同质量训练耗时。

HIA 330 案例是固定 16-node 传输的 256 次 scalar MAC、64 次正负分解 state-VJP MAC、边缘返回/abort 检查。循环、kernel 准备、正负 lane 相减仍在 host，物理参数梯度不在该 primitive 的执行范围。其独立 machine refinement 对 checked multiplication 仍报告 unsupported；原生执行成功不补出该证明。当前结果可作为完整 batch ABI/算子后端的起点。

### HAR 后续执行的正确定位

基线中的 [`task_benchmark/model.py`](../hcsn_continuation_20261218/task_benchmark/model.py) 明确将整段 128×9 传感窗口 flatten，再映射为 22 组四参数零漂移解析 population。其对比研究可以测量该解析 feature map 在标签监督任务中的价值，**并不等于已经检验因果 moving-boundary density-state network**。LIF 对照也是整窗投影后的 8 个恒流内部步，不是完整现代 SNN 代表。

截至本报告固定的研究基线，V1 seed 在 61,005,872-byte 官方 ZIP 下载时触发旧资源契约的 33,554,432-byte 单文件上限，训练未开始；失败记录已保留。V2 已选用正式支持的 `research-3600s-128m-v1` 闭合资源 profile，保留单次提交墙钟 600 秒、准备加科学阶段共享 480 秒的预算、原始源和科学协议，准备工作不等同已得到新任务准确率。本轮原作业回收结果另见 [har_recovered/README_ZH.md](har_recovered/README_ZH.md)：当前读取通道不可用，未取得 V2 训练结果。后续运行应以新实际结果更新科学结论，不能把本段静态审计当执行回执。

## 5. 按影响排序的剩余阻碍与可实施修改

| 优先级 | 阻碍 | 可具体实施的下一项 | 不能由什么替代 |
|---|---|---|---|
| P1 | 新数值模型与产品 loader 未连接 | 为 complete density、refractory queue、边界/计数和数值域定义新的明确模型 family；接已有 artifact owner 与 Agentd load/predict，并做完整 warm-state 恢复 | 将 QVI/polygon bytes 填进 PD01 旧 profile |
| P1 | 连续边界研究与 V1 ZOH 时间含义不同 | 新增 polygon interpolation profile 与 source identity，传递严格 knots、固定的 forecast-origin 信息和完整状态 | 默改 `continuous_time` V1 文本或只给同一个时间 digest |
| P1 | 直接求解没有可诚实使用的发布路径 | 独立版本化 `AffineConstrainedSolve` / `PhysicalIdentification` 等真实方法；绑定冻结表示、设计矩阵、目标构造、解/残差/condition和独立评估 | 用虚构 optimizer steps、gradient digest 或 BP 标签让旧 adapter 通过 |
| P1 | worker→训练→candidate→reload 的主线 caller 不完整 | 实现实际 `HcsnSupervisor`，保持 start/status/cancel 身份，再连 `prepare_hcsn_publication_v1` 与实际加载；对取消/失败/旧状态恢复作针对性验证 | 只生成 struct、receipt 或 fixtures |
| P1 | 同质量任务收益与整体训练优势未闭合 | 保留普通标签、按 subject 分离的任务协议；强 baseline、相同选择预算；记录特征准备、调参、编辑、恢复等总成本和 time-to-quality | 局部反向通过、一次 edit wall time、同实现 GPU/CPU 比 |
| P1 | 通用无 BP 隐层学习仍缺中间目标和识别性 | 直接解用于冻结 readout、可观测低维物理量；全网方案须明确定义最终标签如何产生内部监督及不可识别情形 | 以内部状态教师构造的数据证明普通语义标签下自动成立 |
| P2 | HIA 与 tensor/general VJP 尚未闭合 | batch memory ABI、向量/循环、精度和误差预算、完整 kernel 与参数 VJP；再测实际整步成本 | 当前标量 MAC 资格或语言性能口号 |
| P2 | 公开能力状态没有统一的当期科学摘要 | 将 main、research、真实新执行和默认产品采用各给一个可追踪摘要，保留 source/结果身份和不利结果 | 文档中的 `closed_specification` 计为功能完成 |

上述是实现缺口和研究缺口，非“源码有某个漏洞”的指控。此次只读审计没有修改既有协议、绕过保护或更改训练标签，也没有声称这些 P1 已经全部关闭。针对新研究代码的修正、实际任务训练和远端提交由本轮总报告记录。

## 6. 复核与限制

保存证据检查命令均从研究分支根执行：

```sh
python research/hcsn_continuation_20261218/native/verify_native.py
python research/hcsn_continuation_20261218/native/verify_cloud.py
python research/hcsn_continuation_20261218/native/verify_factorized.py
```

没有运行整个 Rust workspace 测试或重做历史 T4 训练。本次检查时 `PATH` 未找到 `rustc`，因此本文没有新增 Rust 编译成功主张。调用链依据固定源码；模型效果依据其标明范围的保存数据。未来仓库更新须重新固定版本，不能复用本报告的清单数字宣称新 HEAD 已全量检查。
