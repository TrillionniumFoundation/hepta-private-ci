# Compiled population：独立后续协议

此目录是见过第一轮三个种子结果后准备的探索性后续。原轮完整 population 的平均 old/new development 准确率为 16.3333%/12.9861%；参照和原 population 结果继续保留在 [第一轮报告](../results/RESULTS.md)，不覆盖或重跑基线。**本目录源码与验证记录本身不构成新的真实音频训练结果。** 正式执行需要发布后的明确调度许可，其发生与完成由新的云回执和结果原件证明。

## 唯一拟改变的量

保持完整 304 参数模型、固定初始 population law、learned encoder、C/h 读出、固定 waveform log-mel 前端、780 条 calibration 数据和四 panel endpoint。保持原初始化、Adam、批量 32、`generator(seed+100000)` 的更新索引序列、30 process-CPU 秒入场和最后完成更新规则。三个种子仍为 271、577、911，并按此顺序独立串行执行。只在独立导入的 batch module 中换成三个已独立验证的同式 C helper：Bernoulli 值/导数、Gaussian reset/边界导数、Thomas 正向/转置求解。没有 ring buffer 重写、状态截断、readout whitening、预条件器、学习率搜索或额外样本。

新的入口复用原 `run_audio_comparison.py` 的 `fit`、`score`、`gradient_check` 和 `mesh_check`。原二十个源文件以及原模块绑定保持不变，候选 audio module 的 `batch_fv` 引用明确指向另行导入的 batch。**真实执行身份是原二十源、C/bridge、此 runner、协议、检查源、产生的原生库以及云 wrapper 的组合**，不能仅引用原二十源 hash。复合 `SOURCE_MANIFEST.json` 约束旧源和所有额外科学输入；外层 transport manifest 进一步约束整个 overlay 和 wrapper。

粗网格训练和四 panel 推理使用 compiled model。原 `mesh_check` 的 finer model 保留 NumPy 原实现；这是相同加密离散化的独立计算，避免把细网格结果当作替代训练模型。其实际计算成本全部计入。

## 真正固定的对照关系

每个种子复算 calibration mean/std，并与第一轮该种子封存的数组逐项精确比较；相同后复制原 normalizer bytes。初始化与未替换原 model 精确比较，正式 fit 前验证首批索引和第一轮完全一致。预先私有随机数的诊断检查不消耗模型或 batch generator 的状态。

全程没有新的 test；development 已在第一轮看过。候选封存之后才在本次进程解码 development，是流程控制，不能重建未知数据的独立性。后续结果按全部三种子报告，不依据第一个结果改规则。

基线是同一 CPU allocation 上较早取得的第一轮结果，不会为了增加表格再训练。后续单 arm 没有重现第一轮四 arm 的轮换；调度负载、设备时间漂移仍是比较限制。如实际 allocation 改变，必须公开记录，不能继续称作同设备测量。

`reference_records` 保留每个原 seed 的四个原件：`RUN_MANIFEST`、`FIT_SEAL`、`RESULTS`、`NORMALIZATION`，全部逐字节复制。另一个原件索引绑定完整 96 个第一轮科学文件及三个原 ZIP 的 hash；其余 prediction/checkpoint 仍在第一轮公开 results 中，不假称此小 overlay 包含所有旧数组或重建了原 ZIP。

## 成本与失败

这是 POSIX CPU 实验，实际开发验证在 Linux；需要已有 `cc`，不安装工具，不保证 Windows 可用。每 seed 从新路径编译，flags 为 `-O3 -std=c11 -fPIC -shared -fno-fast-math -ffp-contract=off`，链接 `libm`。保存 compiler version、实际编译 CPU/wall、原生库 SHA、加载与检查成本。原生二进制位于源码 tree 之外。

每个正式 seed 先做 fixed synthetic primitive/full-chain gate，再做原有 seed-specific 无标签联合方向导数和初始 16 条 calibration mesh gate。随后一个 30 CPU 秒原 fit helper、一次四 panel endpoint、同 16 条输入上的 final mesh gate。最终 mesh 失败保留模型与结果并明确降级，不能换成 finer model。

更新预算保持原定义。完整 `FULL_CLOCK` 则显式给出 parent CPU、`RUSAGE_CHILDREN` CPU 以及二者之和，涵盖编译器和 version-query 子进程；外层 wrapper 子进程树 CPU 若已含后代，不能再重复相加编译成本。模型/优化器 setup、导入、角色核验、校验、超预算丢弃试算、四 panel scoring、seal 和结果写入全部保留。编写源代码、独立 review 与外部传输各有真实成本，不能把它们当作先前五秒内核 utility 已经包办的免费工作。

外层 wrapper 每次先核原四个 transport part、母 ZIP、二十源/四输入、新 overlay 的完整成员集与 hash，并检查 `cc`；缺失时保留明确 failure artifact，编译和 fit 均不启动。正式科学入口在拟合前与评分前重新核复合身份。捕获的 fit 异常保留最后已入账参数、fit trace、实际 CPU/wall；已完成 panel 保留原预测和 `SCORING_PROGRESS`。强制系统终止或无可写存储可能阻止最末回执，外层仍收集已有文件。没有自动科学重试或参数调整。

## 已完成的封存前验证

[VALIDATION.json](VALIDATION.json) 仅使用合成输入和合成标签，没有解码任何真实音频数组。固定 synthetic primitive/full-chain 比较中，完整状态、读出、全部参数/input/initial-state 导数的最大绝对差为 1.1102230246251565e-15；联合 FD 最佳绝对差为 6.306621891383202e-13。不同 FD 步长结果全部保留，最小步长并没有被假称必然最好。

第二项验证直接调用原 `fit`，只对该 module 的本地 `time` 绑定临时使用确定性测试时钟，保证两后端各恰好两个更新。37 条合成样本、批量 32 强制第二批跨 epoch wrap；两个 batch 的输入和原 generator 的索引精确一致。304 参数初始化精确一致，两个更新后参数最大差 5.828670879282072e-15。Adam、clip、batch generator 和参数入账代码未另写一份替代。**测试时钟的数值不是实测 CPU 或正式预算结果**；单独量取的整个验证实际 parent CPU 为 5.274436973 秒、compiler child CPU 为 0.136757 秒、总 CPU 为 5.411193973 秒，wall 为 3.909510466 秒。该全流程还包括数值库导入，parent CPU 与 wall 无需相等。

两个故障 probe 分别验证真实入口在无效 seed 时、以及原 fit 在任何数值 forward 前抛异常时的回执。故障分支零成功更新，partial checkpoint 精确保留初始化；失败时钟、异常阶段、最后更新计数均存在。开发初次调用另有一处未闭合括号在 import 时被 Python 拒绝，发生在编译或优化之前，已修正后才完成本验证；没有真实科学训练重跑。

这些检查只支持等价实现与可审计执行路径。它们不提供真实分类收益、完整训练 speedup 或无 BP 训练证据；同式 C 后端仍调用反向传播。正式后续的速度与质量只能由新的三 seed 原始结果决定。

## 入口

外层将旧输入包与小 overlay 安全展开到新 workspace；直接入口形如：

```bash
python -B audio_population/stage2_compiled/run_compiled_population.py \
  --data inputs --output /tmp/hcsn-stage2-scientific \
  --build /tmp/hcsn-stage2-native --seed 271
```

输出和 build 必须新建，build 在资格源码根以外。实际云路径由独立 wrapper 管理，禁止用这个示例额外启动第二份真实拟合。封存前 synthetic validation 可用 `verify_stage2.py --work <new-dir> --output <new-json>` 独立复现，它不加载数据文件。
