# 五组推理实现：完整产物与独立复核

**参数预处理消除了原动态实现的大部分开销；本次尚未取得优于静态 T 的墙钟优势。** 同一 Colab CPU 进程中，预备 NumPy 比原 JSON 列表实现快 `7.398593` 倍；预备 NumPy 仍比静态 T 多耗时 `6.9257%`，HIA 又比预备 NumPy 多耗时 `8.4572%`。四组动态实现的所有完整输出逐字节一致。

源码和 payload 在执行前固定于 [11afdd48](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/11afdd48b5ae8e0d08fafbc4e33103b9b65e23b7)。本次复用原确认的全部 3,823 个输入、三份模型、V2 策略及随机流，没有拟合或重选策略。

## 1. 同进程五组对照

每一轮、每个 seed、每行输入都轮换五组执行顺序，并为各动态组重建相同的预定随机流。三轮共 `172,035` 条计时路径，另有 `480` 条预热。主计时包含完整生成、浮点头、实际 refiner、trace 创建、HIA 量化及 ctypes 调用。另存 RNG 建立加生成的总时间。比较、整数 oracle、存储和评分在各组计时结束后进行。

| 实现 | 实际变化 | 平均完整生成，ms/路径 | 计时路径数 |
|---|---|---:|---:|
| 原 JSON 列表 | 原封存 rollout，每次将完整参数列表转为数组并检查 | 1.974521 | 34,407 |
| 预备数组、保留旧检查 | 一次准备不可写 binary64 banks | 0.322684 | 34,407 |
| 预备 NumPy | 同一生成循环，去除准备后重复的参数转换与验证 | 0.266878 | 34,407 |
| 预备 HIA | 只把动作选择替换为固定 Q24/u32 原生入口 | 0.289448 | 34,407 |
| 原静态 T | 无 controller，原通用静态路线循环 | 0.249592 | 34,407 |

单独准备数组的时间比为 `6.119053`；进一步去除重复验证的时间比为 `1.209108`，合计 `7.398593`。HIA 比静态 T 多耗时 `15.9687%`。这些是全部路径总时间的比率，没有选取最快一轮或某个 seed。

![五组完整生成时间](../evidence/inference_benchmark/figures/inference_benchmark.png)

实际环境为 Intel Xeon 2.20 GHz、两个可用 CPU、Python 3.13.18、NumPy 2.4.6；threadpoolctl 在实际进程中观测到 OpenBLAS 使用两个线程。生成、审计和存储至打包前共 `146.612811` 秒。所有逐路径纳秒值、45 个 seed/round/arm 单元、配对比率中位数和 p05/p95 均保留。三轮复用同一批输出流，不能当成独立训练或新的质量样本。

三个 seed 的不可写参数准备分别约 `0.9965`、`0.9413`、`0.9446` ms，每份策略占 `32,320` 字节系数。共同输入/科学源码载入为 `214.0868` ms；三份权重物化与验证分别约 `4.2755`、`3.6946`、`3.5531` ms。原生二进制、proof subject 验证和载入另耗时 `3.7711` ms。这些一次性成本单列，没有混入主路径时间。

三个预备 arm 共享由不可变 bytes 支撑的参数；encoder、生成头和 refiner 输出均现场计算。原 JSON、输入、权重、预备 banks 和源码前后身份一致，所有组使用相同 GC 设置。完整数表见 [timing_summary.csv](../evidence/inference_benchmark/independent_audit/timing_summary.csv) 和 [timing_all_seed_rounds.csv](../evidence/inference_benchmark/independent_audit/timing_all_seed_rounds.csv)。

## 2. 独立核验及 HIA 的实际范围

两份 checker 均未导入 producer 的 records、quantizer 或整数 oracle。它们重建了 57,345 条首轮完整路径及全部 172,035 个计时路径哈希。三个预备组相对原动态组的像素、分数、token、route、trace、MAC 和终止标志逐字节相同，后两轮没有路径变化。utility、quality、accuracy、pixel error、MAC 五项独立重算最大误差全部为 0。

独立路径账本核过 97,578 次 canonical 决策，包含 18,660 次 HIA 决策的六个 ABI 参数。整数动作、浮点动作和 ABI 参数差异均为 0；最大登记 MAC 为 `14,220 ≤ 18,000`。精确最大量化误差为 `2.980217939096974e-8 < 2^-25`。最近阈值距离为 `4.025597405216824e-6`，根 T/I 最近分数距离为 `2.3300228022549163e-6`，支持本批路径的量化等价。

480 条预热只保存计时与比较 flags，没有单独归档完整 step traces。其时间约束、汇总及动态等价标志已检查；不能声称独立重建了全部预热输出。checker 核对了 native 字节、正式证明元数据及 subject，没有重跑 native 或正式证明器。

开发 checker 时的一次 manifest schema 误读和一次 forced_stop 契约误读均有记录。原源码定义 `forced_stop = len(route)==2`，表示用完两个 refiner；修正后的检查明确核这个等式和硬预算。原实验、原始数据、数值容差均未改变。证据见 [完整计时与评分复核](../evidence/inference_benchmark/independent_audit/summary.json)、[HIA 路径复核](../evidence/inference_benchmark/HIA_PATH_AUDIT.json)。

HIA 在此真实执行六个 u32 到 STOP/T/I 的整数选择；神经网络、浮点头和主循环仍由 NumPy/Python 执行。这一极小算子的量化与跨语言调用额外成本已经计入。进一步融合状态更新、向量头或资源检查需要新的完整路径实测，本轮不支持 HIA 加速结论。

## 3. 与原质量确认的关系

动态 sampled utility 为 `0.5962168555065172`，静态 T 为 `0.5927052194962478`，配对差 `+0.003511636010269517`。它使用原确认的同一固定流，不能再算独立确认。原确认的精确有限期望差仍为 `+0.007130631456798342`，原 image-row bootstrap 区间仍为 `[0.006478274156124233, 0.007825992985250024]`。

旧确认中原实现约慢 `6.33` 倍的记录继续保留。两次运行的绝对 ms 不能直接拼成受控加速比较；这次五组同进程对照承担实现优化结论。静态 T 也只是原通用冻结实现，本次没有单独优化静态路径。

## 4. 完整原包与复跑

GitHub MCP 的单次编码请求限制为 16 MiB，因此原 ZIP 按字节分成两卷发布于 [2679d9d8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2679d9d89bab5214db5d7a69ff5ccac1e962c58a)，没有重压缩或筛选成员。两卷重组后为原来的 `17,015,515` 字节、24 个成员，SHA-256 为 `74ab71402d70a001af6b91dd2c504df4ce5f79f4c6c44045cc76baad7cc5e9c6`。

```bash
python research/ndu_continuation_20261223/evidence/inference_benchmark/reassemble_archive.py
python research/ndu_continuation_20261223/inference_benchmark/independent_audit.py \
  --archive research/ndu_continuation_20261223/evidence/inference_benchmark/benchmark_results.zip \
  --confirmation research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --output /tmp/hepta_benchmark_audit_new
python research/ndu_continuation_20261223/inference_benchmark/audit_hia_paths.py \
  --benchmark research/ndu_continuation_20261223/evidence/inference_benchmark/benchmark_results.zip \
  --confirmation research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --output /tmp/hepta_benchmark_hia_audit_new.json
```

重组器逐卷验证并拒绝覆盖不同内容的现有文件；checker 的新输出路径须不存在。Colab 科学作业提交一次、完整收取后释放一次，状态 `COLLECTED`，见 [public_execution_receipt.json](../evidence/inference_benchmark/public_execution_receipt.json)。一次无效 CLI 参数在执行前被拒绝；一次只读分块传输错误从原不可变版本继续读取，均未引起第二次科学计算或重新抽样。
