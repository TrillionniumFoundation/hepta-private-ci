# 冻结协议：原 round 0 的原生完整人口观测

**唯一新实验 ID：`upper32-native-population-round0-d01ae8c518bc-v1`。** 本文件与源码先冻结、交独立审阅，再由明确启动命令执行。目前仅完成输入提取与静态准备，`scientific_execution_started=false`。原 Colab 完成任务、两套保存残差诊断及其冻结包均保持原样。

## 1. 要补的量及范围

旧保存资产有全部候选实际安装的 166 参数、强制设计/drive 行、候选 features/logits，却没有完整的自由/forced 人口 $p_t$。这不足以直接计算参考质量加权或带符号的 `(T−T*)p*`。本次只补这些观测，并检查同源一致性；不运行优化、目标求解、回归、BP、JVP、VJP，不生成或重新筛选候选，不评估 development 数据。

范围在查看新人口结果前固定：原 `direct_search/round_00/` 的候选 index **0..7 全部**，原 `SAMPLES.json` 的 32 例，顺序为 `sample[j]=(37*j+17)%1000`。样本与标签逐字来自原资产。八个 tau 的原顺序为 `[-1,-0.5,-0.25,-0.125,1,0.5,0.25,0.125]`，不按原 acceptable、CE 或新误差选子集。仅 round 0；不扩到 24 round。

这 32 例来自原已使用的 PenDigits fit 数据，不是新确认集。新观测不会改变原比较的胜负、成本或推断强度。

## 2. 固定来源与输入

原 ZIP：`/workspace/scratch/da8d4b2df479/audit/reflected_comparison_v1/RESULTS.zip`，21,510,946 B，SHA256 `68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f`。原源码提交 `9ea7e0641c721818e683bd2eaa4535f0f1f848e5`。`prepare_inputs_v1.py` 对整 ZIP 与原 `ARTIFACTS.json` 的每一选定成员校验大小/SHA，再 create-only 提取。

`INPUT_MANIFEST.json` 固定 45 项、共 2,214,000 B：7 个原源码文件、原 build/version 收据、fit 输入、baseline 原始参数、八套实际候选 `PARAMETERS.f64le`/记录/预测、原 samples/targets/collocation/Q rows，以及两个仅做 JSON 数值解码的小型衍生输入。后两项分别是 u32 样本/标签与 binary64 `adjusted_target`，记录原父成员；没有重新求目标。

核心导入原字文件为：

| 原函数 | 本次用途 |
| --- | --- |
| `data::Data::load/sample` | 原 PenDigits 编码读取；只访问固定 32 个 sample |
| `data::read_initializer` | 读取 baseline 和八套实际安装的 166 参数，不从 requested coefficients 重新安装 |
| `coordinates::frozen_equal/extract` | 验证 frozen134，记录实际 effective upper32 |
| `Network::initial_state` | 记录并逐位核对共同初态 |
| `Network::forward(inputs, TraceMode::Retain)` | baseline 和所有自由候选的原生完整 trace |
| `Fields::observations`、`reflected_law_step` | 按原 `direct::force_example` 顺序重放参考轨迹 |

`direct.rs` 和 `direct_targets.rs` 原字保留为对照，**不导入其 target/solver**。包装器只逐字保留 `Templates` 的标量公式和 `force_example` 中已保存目标驱动的标量顺序，其字段和 law 使用原生实现。

另外固定上一套只读诊断 `upper32-residual-propagation-v1/execution-v1/trajectories/round_00.npz` 的 SHA，用来核对原记录的带符号 feature error；它不会被重写或重算。

## 3. 关键接口与强制回放顺序

新入口为 `native_observer.rs`，独立编译，不修改原项目或 production crate。CLI：

```text
native-observer INPUT_PROJECT_ROOT NEW_OUTPUT_DIRECTORY
```

对每个固定样本顺序执行：一次 baseline 原生 `forward(Retain)`，一次原 forced 参考 law 回放，八次候选原生 `forward(Retain)`。同一个样本的 baseline primal 供 forced 使用，随后释放；无缓存来自旧任务的未保存内存。

原 forced 算法并非直接把保存 drive 喂给 sigmoid。它先令 `desired = original.state.boundary + Templates.displacement(saved_adjusted_target)`，然后按原次序算 `v=(desired−old_boundary)/DT`、`q=(old_boundary+v/RELAXATION−LOW)/SPAN`，记录 `drive=ln(q)−ln1p(−q)`，最后调用 `reflected_law_step`。新包装器保留此顺序，避免把 logit/sigmoid 再往返的不同舍入路径混称为原参考轨迹。

新生成的 10,240 行设计/drive 全部保留，并逐行与原 `COLLOCATION_ROWS.f64le` 比较。没有保存的新人口是本次新计算所得；即使 parity 通过，也不声称逐位恢复了缺失的原 Colab 人口日志。

## 4. 完整人口记录与去重条件

每条轨迹保存时刻 0..80 的全部 40 active、8 age、边界、escape，以及原生质量统计；每个转移保存旧态的 drive、velocity、Call、Risk、底部 events、上沿 returned mass。原生 `Step.state` 是 **新态**；Step 的控制/观测是从共同旧态计算。释放质量是旧态 `age[0]`，不是 events 或 returned mass。

正常输出有 11 对 stream：`common-lower`、`baseline-upper`、`reference-upper`、八个 `candidate-NN-upper`。每份上层记录与对应样本的共同下层组合，恢复完整八 cell 数据。这个去重只在同一次实际运行中对全部下层状态/Step 字段 **逐位相等** 时成立；不是仅凭拓扑推断。

若任何下层不相同，包装器会保存该实际 lower override 的完整二进制轨迹及索引，不丢弃候选，然后将本次 qualification 标记失败。它不会借容差把不同人口折叠为同一份。

### 二进制 schema

均为无头 `f64` little-endian，顺序严格为 sample、time、cell、field；样本数 32，cell 为该 stream 的四个 cell，原 cell 编号由 stream 名声明。

| 文件 | shape | 字段 |
| --- | --- | --- |
| `*-state.f64le` | `[32,81,4,56]` | 0:boundary；1..40:active0..39；41..48:age0..7；49:escape；50:active sum；51:age sum；52:age0；53:`State.mass`；54:mass−1；55:minimum probability |
| `*-step.f64le` | `[32,80,4,6]` | drive、velocity、Call、Risk、events、returned_upper |
| `replayed_collocation_rows.f64le` | `[32,80,4,9]` | 与原 EVIDENCE_ROWS 同序：1,self,lower0..3,negative_Call,Risk,drive |

正常数组合计 **57,237,504 B**；CSV/JSON/资源记录另计。即使全部 288 个参考/候选样本出现下层差异，额外 override 也最多 46,227,456 B。原生总输出硬审计上限 128 MiB，不生成 24 round 的近 GB 轨迹。单文件均小于 16 MiB。

## 5. 提前固定的资格检查

原 native 函数的边界、速度、概率与质量检查保持原样。额外记录原生最小概率与质量误差，不裁切负数、不重归一化人口。后续真实数分析是否满足非负单位人口前提，要看实际记录。

`audit_observations_v1.py` 只读新保存数组/CSV与原文件，不调用模型/law/solver。提前固定以下绝对容差，所有相对容差为 0，同时保存逐位相等数和实际最大偏差：

| 对比 | 绝对容差 |
| --- | ---: |
| baseline 和八候选原保存 features | `1e-12` |
| 原保存 logits | `1e-10` |
| 原 forced features、全部设计行 | `1e-12` |
| 全部原 saved forced-drive | `1e-10` |
| 旧保存 signed feature error | `2e-12` |
| 质量分组重求和 | `1e-12` |
| `b[t+1] = b[t] + DT*v[t]` | `1e-14` |
| 下层去重许可 | **逐位相等，不使用数值容差** |

容差分别用于跨 libc/打印回读的同源一致性诊断，不当作严格数值误差界；任何超限保留为失败，不调容差后把同一 ID 改为通过。保存原样本/标签/候选序号、参数/frozen134、共同初态、完整长度、非有限数、年龄释放索引、观测与设计行、原 features/logits、输入/source 冻结后未变化等检查结果。

有效输出也只意味着同源人口观测资格，不证明某候选收益提升、长期稳定或 BP 优势。参考质量/有序 forcing 的进一步统计应作为显式只读分析，不能把观测本身叫理论验证已闭合。

## 6. 新平台、资源和实际调用计数

拟用当前共享 **Linux x86_64 CPU** 的独立本目录。不是原 Colab 运行，也不是 main Mac 的运行，不使用 ROG 已退休 target。选择此平台的具体依据：原任务实际构建所用 Rust 1.95.0 编译器仍可读，路径与 SHA 与原 `BUILD_RECEIPT.json` 完全相同；模型仅 166 参数和固定小状态，无 GPU 或大依赖需求。没有创建新的 Colab/Kaggle request，没有借旧请求身份。

编译器：`/workspace/scratch/da8d4b2df479/.tools/rust-1.95.0/bin/rustc`，644,784 B，SHA256 `bff349e72704ff70bc08a234a3847338e797065bbedde5e556808bc87b7bf7c6`。仅固定可执行文件与版本，不冒称完整工具链哈希。编译命令使用原 `--edition=2024 -O`，没有 `target-cpu=native`，没有 cargo、registry、下载或原 target 恢复。

| 阶段 | 上限/预期工作 |
| --- | --- |
| 源/input 准备 | 已完成；45 项逐字提取/纯数值解码，模型调用 0 |
| 编译 | 一次；单 CPU，wall/CPU 各 180 s，地址空间 1 GiB |
| 原生观测 | 一次；单 CPU，wall/CPU 各 120 s，地址空间 512 MiB |
| 原生 forward | baseline 32 +候选 256 =288；每次 80 步，共 23,040 个完整 body trace step |
| 原生 forced law | 32×80=2,560 次；upper phase 32×80×4=10,240 次 |
| 初态 | 显式 9 次；成功 forward 内部另按原源码调用初态，分别记账，不混成显式次数 |
| 只读 parity | 一次，wall/CPU 各 60 s，地址空间 1 GiB；新增模型/law/CE 调用 0 |
| 训练/求解 | target、regression、VJP、JVP、CE、training update 全部 0 |

全部成功时原生 population law 合计 25,600 次八 cell 更新，计 204,800 个 cell step。若某个 `Network::forward` 返回错误，无法从失败返回值获知其内部精确完成步数，报告只给显式尝试数/完成数与返回 trace 长度，不补造部分内部成本。

`run_observation_once_v1.py` 逐阶段保存 argv、PID、真实退出码、超时/信号、wall 与 RUSAGE_CHILDREN CPU delta；native 自己保存实际 `/proc/self/status` 和 `/proc/self/limits`。请求限制是每进程限制，不当 cgroup 总额。外部货币价格不可从本工具确定，不虚构美元成本。

## 7. 启动、失败与封存

审阅前不运行 compiler/native/audit。唯一启动命令为：

```text
python3 run_observation_once_v1.py --execute-reviewed-protocol
```

它先核 `FREEZE.json` 的全部源码/输入/外部 pin，检查原编译器和平台，至少保留 256 MiB 空闲盘；然后 create-only 创建 `execution-v1`。目录存在就拒绝，没有自动重试或清理。普通超时只终止该 runner 自己创建的子进程组，原退出/部分日志保留。编译错误不算科学运行；native 已开始而失败则明确记录开始与部分结果。

源码和输入冻结前后核对；日志、原生结果、parity 检查、实际输出逐文件哈希、所有失败与新的资源成本保留。没有修改原残差 V1、改良常数 V1、原比较 ZIP 或原 Colab 请求。新结果只能单独追加。
