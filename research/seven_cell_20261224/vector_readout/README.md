# HIA 批量多头读出：真实向量、完整预校验与成本对照

2026-12-25。整体七谱系判断、近期研究、数学条件和产品接入计划见
[AUDIT_AND_PLAN_ZH.md](AUDIT_AND_PLAN_ZH.md)。本目录是该计划中已执行的数值切片。

最新完成两项独立切片：R5 在不增加特征维数或参数个数的情况下替换两个目标相位记忆坐标，
开发集 final NMSE 相对周基线降低约 21.52%，但双头 MAE 变差、85 周中 44 周更差；
完整原件见[一次执行交付清单](results/metro_r5_delivery_manifest.json)。
[MEM 目标相位环](MEM_PHASE_RING_ZH.md)另完成 11 项原生门禁和成本测量，尚未接入冻结 R5。

## 实际改变

旧 SITE 研究已证明原49参数头的范围与投影会限制可达到的预测误差。
本实现提供最多1024行、64特征、16头的一次HIA调用，输入向量在各头间共享，
系数及bias范围扩大到[-8,8]，最终输出裁剪到[0,1]。它没有增加新的观察信息。
训练仍是独立Python参考过程；当前代码没有接入默认Agentd，也不替代实际stem编码器。

[readout.hepta](readout.hepta) 经 Hepta
`62649f3b05e84ef1309837de52958ca6df8fb923` 的宿主编译器直接生成x86机器码，
外部工具只负责ELF链接。编译器仍由Python宿主运行，本轮没有证明编译器自举或通用正确性。
[adapter.py](adapter.py)负责真实缓冲区分配、数值域检查、guards和结果解码。

### ABI

`readout(rows:usize, features:usize, heads:usize, weights:readbuf, inputs:readbuf, outputs:mutbuf) -> u32`

每个buffer在C边界展开为(pointer,byte_length)，C返回值必须用`uint64`接收：
高32位为foreign wrapper状态，低32位为HIA Core状态，二者不能混淆。
Q=2^24；输入按`x_q24+Q`、系数按`w_q24+8Q`编码为u64 little-endian。
每个head的bias是该行最后一项。输入范围[-1,1]，输出按row×head排列。

| Core状态 | 含义 |
|---|---|
| 0 | 成功 |
| 1 | shape或source精确长度错误 |
| 2 | 输出容量不足 |
| 3 | 任一weight/bias超界 |
| 4 | 任一feature超界 |

foreign wrapper另外检查extent、null、地址范围与mutable alias。
shape、长度和所有数值先验通过后才写第一个输出。包括最后坐标非法、rows=0但weights非法，
均保持全部输出字节；成功时保留未用的尾部。
输入必须在调用期间稳定，外部调用者仍负责提供真实、有效、无并发修改的存储。

点积只在最后一次除Q时取nearest ties-to-even。整个合法域的累加界为
`520Q² < 2^58`，signed i64足够。形状验证在任何尺寸乘法之前，避免先溢出后检查。

## 本轮实际验证

- 本地Python3.12/x86：11/11测试，96组随机矩阵分别等于Fraction与Python整数oracle；
  最大1024×64×16形状、舍入、极值、最后坐标消费、失败原子性和真实ABI拒绝均执行。
- 专用Colab CPU/Python3.13/x86：重新从同字节HIA源码编译，原版11项测试全部通过。
  云编译约0.292秒；两地ELF摘要不同，分别记录，未声称二进制逐位可重现。
- [REVIEW.md](REVIEW.md)记录作者关系、数值界、源码摘要和验证边界。
  [local_tests.txt](results/local_tests.txt)、[colab_tests.txt](results/colab_tests.txt)
  为实际测试输出；[colab_core.json](results/colab_core.json)为云构建/调用记录。

### 相同矩阵的调用成本

[benchmark.py](benchmark.py)固定256行×12特征×7头，1792个输出逐位一致。
7次计时样本的中位数见[原始计时](results/local_benchmark.json)。

| 路径 | 批量一次 | 逐行逐头1792次 | 逐标量/批量 |
|---|---:|---:|---:|
| 预先打包的原生FFI | 0.5731 ms | 3.9780 ms | 6.94 |
| 完整Python adapter | 1.6354 ms | 37.4513 ms | 22.90 |

同输入NumPy float64矩阵基线为0.01588 ms。当前HIA批量路径依然明显更慢，
收益来自减少小调用和重复宿主工作，不能解释成胜过BLAS或端到端Agentd加速。
完整adapter计入打包、分配、来源/guards核对、FFI与解码；不含编码器、训练、网络和持久I/O。
云侧另外测得128×24×6完整调用平均3.529ms，最大形状平均95.382ms；
它们是不同硬件与形状，不能直接与本地表作加速比。

## 复现入口

在固定Hepta提交的完整干净源码检出上构建，需Python和Linux x86-64系统链接器：

```bash
python -B research/seven_cell_20261224/vector_readout/build.py \
  --compiler /path/to/Hepta \
  --out /tmp/hepta-vector/readout.so \
  --receipt /tmp/hepta-vector/build.json
python -B research/seven_cell_20261224/vector_readout/test_adapter.py \
  /tmp/hepta-vector/readout.so -v
python -B research/seven_cell_20261224/vector_readout/benchmark.py \
  /tmp/hepta-vector/readout.so /tmp/hepta-vector/benchmark.json
```

`build.py`核对compiler HEAD与tracked文件。源码检出应保留真实`pyproject.toml`、
`hepta/`、`docs/`和所需`examples/hia_bootstrap/`；安装包则使用原包的`hepta/_data/`布局。
不得通过伪造marker跳过资源身份。基准另需NumPy。

以上原始数值切片只涉及 research Python/HIA/Markdown。当时仓库 formatter 检查无适用组，
没有运行 Rust 门禁。后续实际 Rust 参数准入及两包验证另见本页末节，不能用数值测试替代。

## 任务数据实验

采用[预先冻结协议](PROTOCOL.md)：SITE只是曝光开发重放；UCI849 Tetouan采用因果窗口、
40/20/40时间切分、至少22行purge、训练侧归一化、固定lambda=1和未来预测先冻结后一次评分。
协议本地下载前冻结为`6e0f890608abac7a74484a0598f0bc5306e9438e`，
GitHub发布为`7f74a2db29ad5fd7f20ca4c68ca95c89afcf74fa`，文件SHA一致。
完整分析与逐头分数见[真实数据结果](DATA_RESULTS_ZH.md)。

| 实验 | 本次实际结果 | 可支持的结论 |
|---|---|---|
| Tetouan新域 | 持久值final NMSE 0.0965623；HIA岭回归0.1551514；选择阶段已选持久值 | 52,308个分数与整数oracle一致，未获得跨域预测优势 |
| SITE曝光开发集 | 选择集选均值加半变化，C Brier 0.0421282；旧类下界算术复算0.0904079 | 新表示/数值域突破旧限制；不能当作未见数据验证 |

Tetouan科研进程第一次exit0；外层Runtime因声明了正常时不存在的日志产物而failed，
原失败记录保留，原结果取回后按hash核验，没有重跑final。SITE修正日志创建后首次执行成功。
SITE 31秒采样抖动与少数长间隔均保留，只复现原行窗口，不宣称固定30秒任务。
扩大范围、改变特征汇总和偏置盒是联合干预，尚未分离各因素的收益。

[端点索引](results/tetouan_indices.json.gz)是事后只读派生，无重新拟合/评分；
解压原件SHA为`b1615811c49b29e71715c3e418b1cc4559640e72fa58c41e2760306fe53ed8a0`。
[协议来源](results/protocol_provenance.json)及[索引元数据](results/tetouan_indices_metadata.json)给出核验信息。
两种数据集的计时包含一次额外batch/scalar等价调用后再预热，具体差异保留在结果报告。

[分支增量核对](branch_delta_review.json)补入robust-credit、native-gate和NDU多模态候选。
已有CJ06及受控普通任务接线、局部预测/购买策略正结果，应复用而非重复实现。
仍需解决默认生产接入、跨服务恢复、完整成本及跨域多代收益；本分支未改变这些默认行为。

## 后续已实现的 signed 数值接口

[SIGNED_PROFILE_ZH.md](SIGNED_PROFILE_ZH.md)给出另一个明确导出的 `readout_signed`，
支持带正负号的预测残差及价值。原输入/参数域不变，输出不做区间裁剪，最大形状界为±520Q24。
本地8项测试通过，包括96组随机矩阵与两种精确参考核对、正负ties-to-even、最大形状和实际ABI拒绝。
原 `[0,1]` 读出源码及已评分实验均未修改。随后 signed primitive 在下述 Metro R4 中真实执行；预测质量未胜过冻结基线。

原 `readout` 的每个 head 是独立的 `[0,1]` score，Tetouan 使用它表示归一化负荷。
它不保证概率语义、各 head 之和为 1 或校准。新增 Rust 参数 profile 因此命名为
`UnitInterval`（制品字段 `unit_interval`），仍对应 `readout` 导出；完整 signed 数值接口与
为兼容旧回执而受 L1 约束的 `SignedWire` 参数 profile 也须区分。

[INTEGRATION_GAP_ZH.md](INTEGRATION_GAP_ZH.md)逐项核对真实参数owner、单标量Reader、
source/model/runtime身份、next-use及CJ06，指出三条研究分支不是一个累积产品。
新向量权重需要新的composition；完整signed值域超出旧±8Q回执。
[RUNTIME_ZH.md](RUNTIME_ZH.md)保存现网显式v9拒绝、隔离新版worker成功及资源生命周期证据。

[NEXT_PRED_PROTOCOL_ZH.md](NEXT_PRED_PROTOCOL_ZH.md)冻结下一轮同维时间表示、因果归一化、
持久值残差与最终裁剪对照；其 R2 严格未见确认用途未执行。后续明确标记的 R3/R4 开发运行另列如下。
其R2修订和[pred_math_review.py](pred_math_review.py)用4组合成人工例子核对单位、函数类、
正则化几何和Q24平移边界，结果不包含任何新的真实数据拟合或评分。

[候选数据历史核查](NEXT_PRED_DATA_HISTORY_ZH.md)限定并记录已检查的快照、正文及运行清单；
未发现Metro既往使用原件，但不能据此证明全项目未见数据身份。
[耦合稳定性](COUPLED_STABILITY_ZH.md)给出完整增益矩阵条件与两个固定数值系统：
64次实际signed HIA调用、128个输出逐位匹配精确参考及逐步误差界。
局部自反馈收缩和SignedWire参数合法不足以推出耦合稳定，实际七owner接线仍需单独验证。

## Metro R3/R4：完整真实结果与具体表示缺口

R3 的 466 个 fit 端点未达预定 512，因此在拟合前停止；R4 在已知资格失败后仅把 fit 门改为 400，
在 `ce5b9ed463c4730933a354cc240731a3badf3ee6` 冻结 18 文件并单次执行。
这是条件修订后的开发比较，不能改写 R3 失败或声称项目级未见确认。
共同 fit/selection/final 为 466/426/1866 个完整逐小时窗口，目标为 1h/6h；
八次同维拟合形成 S/N/P/C 的 16 个条件，另有四个简单基线，所有结果均保留。

| 主要结果 | 本次实际值 |
|---|---|
| selection 的学习候选 | `s1_n1_p0_c1`，NMSE 0.2537621 |
| selection 实际采用 | `previous_week`，NMSE 0.1175618 |
| final 学习候选 / 周基线 | 0.2592800 / 0.0897859 |
| 最终 85 周 | 候选 10 周更好、75 周更差；不视为 85 次独立试验 |
| 新头实际采用增益 | 0；原选择规则保留基线 |
| 同模型 native/float final NMSE 最大差 | 约 `3.60e-9` |
| 候选全流 HIA batch / scalar / NumPy | 79.235 / 84.025 / 71.575 ms |
| 同时钟周基线全流 | 1.132 ms |

完整 [PRED_R4_RESULTS_ZH.md](PRED_R4_RESULTS_ZH.md)包含全部条件、两头、85 周、主效应/交互、
输入/输出裁剪、四个新进程恢复、未来扰动及各成本口径。44,128 个主要数值核对输出均匹配整数参考；
大量原生调用来自验证和基准重放，不能计成独立训练尝试。完整原件的身份见
[交付清单](results/metro_r4_delivery_manifest.json)，首次资格失败、预测冻结及一次评分标记均保留。

当前主要表示缺口已经具体化：S1 保存 168 点均值，却没有读取目标对齐的周滞后。
在固定 N0 坐标中，可保持所有 S1 特征不变而改变 `Y_(t−167)` 或 `Y_(t−162)`；
这证明摘要不能区分所有目标相位。它是下一次受控 MEM 检索实验的依据，尚不能单独解释全部实际误差。

![Metro R4 的完整质量、全流成本与逐周结果](results/metro_r4_evidence.png)

图由 [plot_metro_r4.py](plot_metro_r4.py)仅读保存的 JSON 生成，没有重拟合、重评分或重选模型；
[figure_metadata.json](results/figure_metadata.json)绑定三个输入、脚本及 PNG/PDF 的摘要。

## 后续已实现的严格 simplex 数值接口

新增 [readout_simplex.hepta](readout_simplex.hepta)，显式导出 `readout_simplex`。
同样支持最多 1024×64×16，但它在任何输出写入前精确检查**量化后的完整模型**：
每行 bias≥权重绝对值和、bias 总和等于 Q、每特征列权重总和为零。
这些条件对完整输入盒上的仿射概率合法性充要。联合最大余数舍入保证所有返回行非负且总和精确等于 Q。

| 导出 | 数值意义 | 最后一步 |
|---|---|---|
| `readout` | 独立 `[0,1]` score | 单头 nearest ties-to-even，然后 clip |
| `readout_signed` | 有符号仿射量，完整原语可达 ±520Q | 单头 nearest ties-to-even，不 clip |
| `readout_simplex` | 同一行各头组成精确 Q24 分布 | 最大余数联合分配，同余数按 head 下标优先 |

[数学与独立源码审阅](SIMPLEX_AFFINE_THEORY_ZH.md)给出充要条件、无溢出部分和界、
紧 L∞/L1 误差界、逐参数舍入反例和可行联合参数量化构造。
实际实现复用输出空间暂存 Q48 accumulator，以 `2^62` 标记选中项；复杂度 `O(RHd+RH²)`。
输出只在成功返回时是 Q24；独占借用期间不得并发观察中间值。

首次本地构建成功，11/11 原生测试通过：96 组合法随机模型与双精确参考、最大形状、
两个 16 头紧界、独立 nearest 丢失概率质量、三类模型约束拒绝、整批末输入拒绝、实际 ABI 与尾部保持。
unittest 内部 0.855 秒、外层进程 0.952524 秒；ELF 为 31,816 bytes，
SHA256 `2c30b1acf9b4bb37366ecad98bd3d11e1ee50a687f25a717c548ec855c56d1c0`。
见[源文件清单](results/simplex_source_manifest.json)和[实际测试日志](results/simplex_tests_v1.stderr.txt)。

```bash
python -B research/seven_cell_20261224/vector_readout/build_simplex.py \
  --compiler /path/to/Hepta \
  --out /tmp/hepta-vector/readout_simplex.so \
  --receipt /tmp/hepta-vector/simplex-build.json
python -B research/seven_cell_20261224/vector_readout/test_simplex.py \
  /tmp/hepta-vector/readout_simplex.so -v
```

严格概率合法性不表示统计校准或质量提升，也不替代 HCSN 约束学习 QP。
这三个数值 profile 不互换参数语义；现有真实数据实验继续绑定各自冻结的原 profile。

## 原 owner 上已实现的 Rust 参数准入与同步使用

[接入审查及实现状态](NATIVE_INTEGRATION_PLAN_ZH.md)记录实际新增的
`AffineParameterProfileV1`、`OwnedAffineParametersV1` 和原
`AgentdCellParameterReaderV1::with_current_material`。
它们核对原参数 CAS、source encoding、坐标单位、runtime composition 与 CURRENT，
并在短同步回调前后使用原时钟重核、持续持有原 parameters→artifacts 两个 owner 锁。
该 Rust 准入切片不加载 native image，也不发放 source/FinalUse；实际 ordinary Reader 接缝与 image owner 仍需接入。

原七文件版本已通过 scoped fix/fmt、targeted 17 项、agentd 401 项和 worker-host 197 项。
**两个完整包合计 598 项通过，原配置 12 项跳过**；17 项 target 已包含在 401 中。
原首轮缺少 `codex` 测试前置二进制的 3 项失败、收集器路径更正和后续完整通过均保存，
详见[最终门禁](results/rust_final_gates.json)。这不是全 workspace gate 或默认产品激活。

随后新增 [Simplex 参数准入](SIMPLEX_ADMISSION_ZH.md)：原 ArtifactOwner/CAS 下对量化后的
行非负界、总偏置 Q 和逐列零和做整数检查，并绑定最大余数/原 head 下标平手规则。
旧两个 profile 的 runtime 合同字节保持兼容；同一概率头可以映射到乱序但独立的输出坐标。
这两个文件的后续版本通过 [602 项完整包门禁](results/rust_simplex_gates.json)
（agentd 405、worker-host 197；原 12 项 skip），21 项 target 包含在其中。
两次版本的记录分别保留，不累计为 1,200 个不同测试；本轮没有重复真实数据或原生数值资格。

## 已实现的研究主映像 owner

[pinned_image.py](pinned_image.py) 要求独立宿主选择的 ELF 和 process-image 摘要，
将读出的同一主 ELF 写入带 kernel seals 的 memfd，并核对所选导出的实际映射。
进程存活期最多保留 8 个加载尝试，不驱逐、不回收已尝试的 FD 路径名；恢复子进程必须重新 bootstrap。
[13 项独立进程测试](results/held_image_tests_v2.json)全部通过，覆盖三种真实导出、路径替换/删除、
实际 seals、加载前后失败生命周期、容量及真实外部 linker 旧 FD 别名。
原 FIFO 阻塞失败与修复前后日志均保留，见[加载说明](HELD_IMAGE_ZH.md)和[独立审阅](HELD_IMAGE_REVIEW_ZH.md)。

这项边界实际绑定主 ELF 字节和导出入口；可信 Python/libc 依赖、原 source admission、参数 CURRENT
及 FinalUse 仍需各自验证。它没有自动激活原 ordinary Reader，也没有把数值资格转成任务收益。

## Metro R5：同维目标相位记忆的实际结果

[R5 协议](PRED_DEVELOPMENT_R5_ZH.md)及 31 份执行源码在 `dc9813dee7bab5f0116d6c55f91a53077cbfdad9`
冻结后单次运行。A 保持 R4 的 S1/N0/P0/C0；B 仅把两个交通量特征换为 `t−167h` 与 `t−162h`
的历史坐标。两臂均为 24 维、2 个 head、50 个系数，共完成 2 个模型/4 个线性解。
选择、检查、成本和预测摘要先冻结，再建立一次评分标记；原 R3/R4 文件与冻结源码未变。

| 观察 | A | B | 周基线 |
| --- | ---: | ---: | ---: |
| selection NMSE | 0.26043142 | 0.08313039 | 0.11756179 |
| final NMSE | 0.25258089 | 0.07046172 | 0.08978593 |
| final 1h NMSE | 0.10513654 | 0.05513402 | 0.08650545 |
| final 6h NMSE | 0.40002523 | 0.08578942 | 0.09306642 |
| final 1h MAE，源单位 | 463.9591 | 323.0099 | 315.9035 |
| final 6h MAE，源单位 | 963.0253 | 354.1114 | 318.8537 |

预定 selection 规则选择并采用 B；final 的总体 NMSE 和双头 NMSE 均优于周基线，
因此冻结的局部开发正判据通过。与此同时，B 的双头 MAE 都差于基线；85 个自然周中，
相对周基线为 41 周更好/44 周更差，相对 A 为 83/2。这些周来自相关时间序列，不能视为独立试验。
它是 R4 曝光后的表示开发实验，不是未见项目确认、普遍优势或 RSI。

[原始 run](results/metro_r5_run.json)和[外层执行记录](results/metro_r5_execution_summary.json)
分别为 3.5513 与 3.7698 秒；成本的完整范围及全部样本见[costs](results/metro_r5_costs.json)。
两个全新进程各恢复 212 个后续端点，float/整数输出与完整末态逐字节相同。
父进程 21,504 次与恢复子进程 424 次 native 调用主要来自核对/成本重放，不能说成训练迭代。
完整 31 工件索引保留六个 NPZ 的身份；原 NPZ 仍在本任务 runner，不以重评分代替取回。

## MEM：独立 HIA 目标相位状态原语

[mem_phase_ring.hepta](mem_phase_ring.hepta)以显式 tick、period 和完整有界状态保存 168 行历史，
逐小时完整时段输出上述两个目标对齐的 lag；缺口重新暖机，所有拒绝在首次双 buffer 写入之前完成。
它只复制已编码 word，额外数值误差为零；动态归一化需要另一份状态合同。

首轮通过后，独立审阅实际复现了包装在原生成功后解码异常仍发布状态的缺陷。
修后先解码再发布、不确定失败使 owner 失效，新增门禁与原失败均保留。
[当前 11 项门禁](results/mem_phase_tests_v2.json)包括真实 ABI 拒绝、边界、回绕、并发、异常及新进程恢复。
[固定成本](results/mem_phase_benchmark_v2.json)每路径每维 2,048 事件：完整包装中位数为
48.4107 ms（d=4）和 364.1515 ms（d=64），deque 为 2.6936/20.2146 ms。
原生路径逐事件扫描全部 168d 状态，校验边界强于私有 deque，当前测量未显示加速。
下一步由现有 MEM owner、source/FinalUse 和 journal 接管其实际持有与恢复，详见
[合同、推导、原始失败与费用](MEM_PHASE_RING_ZH.md)。
