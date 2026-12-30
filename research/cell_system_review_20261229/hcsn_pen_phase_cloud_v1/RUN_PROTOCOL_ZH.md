# 固定 HCSN Pen Phase：3498 行配对消融执行协议

## 1. 研究问题与版本

本轮在已有 `HCSNPD01` checkpoint 上，测量相位项对冻结模型输出的实际影响，并检查去相位事件基底与解析基底的有限精度差异。数据、模型、三个数值版本及输出布局均在正式运行前固定。

| 版本 | 推进与输出 | 比较含义 |
| --- | --- | --- |
| A `original` | 原事件推进，`filtered + phase + 0.2 * shape` | 当前冻结模型的描述性基准 |
| B `same_events_without_bump` | 与 A 相同事件状态，输出 `filtered + phase` | 删除 bump 对已有 readout 的影响 |
| C `reset_free_base` | 同驱动下 `z ← 2d + (z−2d) a` | 解析基底的实际 f32 递推 |

三个版本共享冻结输入变换、表、embedding、gain 和 readout；每行从零状态开始。48 维特征由 24 个单元输出的八步均值与末值组成。A/B 共享同一事件计算，C 不提供独立事件数。输出里的 spike count 属于原事件模型。

每行另调用生产库 `HcsnPenPhaseV1::predict`。只有原生产模型与 A 的十个 logit 位模式及事件数全部相等，才能继续记录该行。任一不等、非有限值、解析失败或输出错误都会使本次运行失败。这个一致性检查不要求 B/C 与 A 相等。

理论和一般验收项见 `../hcsn_pen_phase_reduction_v1/THEOREM_ZH.md`、`GRAZING_STABILITY_ZH.md` 和 `ABLATION_ACCEPTANCE_ZH.md`。本协议是本次有限数据执行的具体范围；那些文件提出、而本轮未实现的分析不会被记为已完成。

## 2. 固定输入与科学身份

- 模型：10,664 B，SHA256 `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`，Git blob `e75366b67a654351bd60cf94fa97cd354c2aaf4c`。
- 官方 `pendigits.tes`：234,366 B，SHA256 `8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015`，严格保留 3498 行原始顺序、16 个坐标和第 17 列标签。坐标取值 0..100，标签 0..9。
- 输入顺序核验：由此 CSV 确定性构造 `PEN8RAW1` 的 55,980 B，SHA256 `6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81`，与原历史 pin 相等。这是本轮重建并比较摘要，不声称恢复了原历史文件。核验没有执行模型。
- 历史八行 fixture 的类别字段是旧预测，不是真实标签。本轮准确率只使用官方 CSV 末列。
- 原始数据来自 [UCI 官方页面](https://archive.ics.uci.edu/dataset/81/pen-based+recognition+of+handwritten+digits)，CC BY 4.0，DOI `10.24432/C5MG6K`。私有任务传输包包含项目模型和可执行文件，数据本身仍标记为公开来源。

项目曾观察过这个测试集，因此本轮属于已知公开基准上的回顾性描述比较。不会将它作为新独立 RSI holdout，也不会根据本轮结果调参后覆写同一实验。训练更新数固定为 0，模型采用数固定为 0，原生 HIA 调用数固定为 0。

## 3. 数值实现与实际构建

执行文件是基于仓库 `22e2aa9fac5d6c4aa230210d52a49c5645db86cc` 加入最终五个 example 文件构建的静态 GNU Linux x86_64 程序。五个源码已发布于 `b6d202b1ba41c78b0b3947437b3a59d3c6965888`；这不把整个较新工作分支追认成原构建输入。

`program.bin` 长 1,410,336 B，SHA256 `1c2a8f4584371e503539d2d6374fdec26af18003c4c753f461b7c347ec8ac66f`。完整 `BUILD_RECEIPT.json`、命令、Rust/Cargo 版本、编译选项与 ELF 检查原文随本协议发布。Rust 1.96.0，`--locked --offline --release --target x86_64-unknown-linux-gnu`，基准 x86_64 指令集，`+crt-static`。已检查无 interpreter、共享库依赖和符号版本依赖；这些静态检查本身不是云端运行成功。

C 使用 A 已实际算出的 f32 drive，衰减为 `exp(-0.2_f64)` 转为 f32；逐次运算次序由冻结 Rust 源码固定，readout 使用 `mul_add`。理论实数恒等式不自动保证 B/C 在 f32 下逐位相同，阈值附近的有限差异将保留。

## 4. 资源、执行及失败处理

优先执行 HeptaRuntime 的 Colab CPU 私有输入工作流，资源档为 `private-ml-cpu600-as16g-art96m-v1`。采用现有档位约束：每输入文件最多 4 MiB、总输入最多 8 MiB、每输出文件最多 4 MiB、总输出最多 96 MiB；单核亲和、nice 至少 15、每进程地址空间上限 16 GiB、每进程 CPU soft/hard 550/560 s。此档位未声称 cgroup 或聚合进程配额。提交源最多 262,144 B，计划 timeout 600 s，loader 的单次子进程等待最多 540 s。具体任务 ID、账号、生成提交源和 manifest 摘要由同提交的 `RUN_BINDING.json` 固定。

loader 先核对实际运行环境、任务 attestation、全部输入字节和静态 ELF，再以五个固定 CLI 参数启动程序。每次正式任务只启动一次。成功后核对完整输出集、行号、尺寸、关键 RESULT 字段及输入字节未变。失败、超时、非零退出和已有部分输出都保留。没有出现的输出保持缺失，不能填入伪造空结果或把失败当作成功。收集失败时，应按真实存在的产物补取；补取不等于重复模型执行。

若云端准备或执行失败，先保存真实阶段与失败原因。后续更换执行环境、源码或模型必须有新的输入身份和单独执行记录；不得覆盖原失败。这份协议不预先宣称 Colab/Kaggle 一定可用，也不将本地执行记为云端执行。

## 5. 原始结果布局与预定复核

`PREDICTIONS.bin` 使用 `HCPABL01` 和 little-endian u32 行数头。每行 706 B：全局 u32 行号、u8 标签及 A/B/C 预测、u16 原事件数、三组各十个 f32 logits、三组各 48 个 f32 特征。3498 行共 2,469,600 B。

轨迹按 512 行分片：前六片各 2,754,572 B，末片 426 行、2,291,892 B。每片都有 `HCPABT01` 和本片行数头。每行原全局 u32 行号后，按 step-major / cell-major 保存 192 组七个 f32：drive、voltage、filtered、raw base、reduced base、bump、original output。七片原记录合计 18,819,240 B，加七个头共 18,819,324 B。序列化保留原 f32 位模式。

收集后从原始字节独立复核：

1. 输入、输出和收集 manifest 的长度及散列；所有 header、行号、记录数、真值标签及有限性。
2. 从十个保存的 logits 重算严格 argmax，tie 时选最小类别下标；报告各版本正确数、混淆矩阵、tie 数、top-two margin 与接近并列的原行号。
3. 对 A/B、A/C、B/C 分别记录两者都正确、第一者正确第二者错、第一者错第二者正确、两者都错，以及类别分歧和数值差。所有样本保留，不挑选有利行。
4. 从轨迹核对均值/末值特征的来源，分别报告 A−B、B−C、A−C 的特征及 logit 最大差和对应原行号；统计原始基底与 reduced base 差、bump 范围、phase clamp、事件总数。需要额外算术或未记录中间状态的项目，明确标注方法与未检范围。
5. 复核摘要统计与 RESULT 一致。若出现差异，保留原结果和复核错误，先定位而不重写原件。

本轮轨迹未保存 free、hit、remainder 的全部中间值，不据此声明它们已全部得到逐步区间资格。有限样本浮点差也不是全域误差上界。若后续加入向外区间或 readout 严格边界，将作为另一个注明输入和成本的分析。

## 6. 解释与成本

冻结消融变差说明现有权重使用了相位特征；它不能单独证明无相位模型在公平重新训练后无法达到同等质量。B/C 的类别分歧要结合 f32 误差和原 margin 报告。没有可核验的逐行 writer ID 时，不虚构分组或把所有行当作独立书写者做显著性声明。

本轮每行执行一次生产原模型及一次含 A/B/C 的 instrumentation。它不是三套相同开销的独立性能基准，不能从其时间推出 C 的加速倍数。`reference_seconds` 与 `instrumented_seconds` 位于 `loop_and_output_seconds` 内，后者还包含原始写入；loader 运行、编译、环境准备、传输和复核时间另计。嵌套时间不能相加。实际进程资源由可获得的原始记录报告，未提供的能耗、费用或长期运行成本保持未知。

成功标准是完整且可复核的这次冻结比较，不以某个版本获胜为条件。正确率降低、基底近并列翻转、失败与成本都会保留。该结果用于决定后续干细胞数值 profile 与研究计划，不授予任何生产 owner 权限，也不等同于七族系统或一般 RSI 已闭合。
