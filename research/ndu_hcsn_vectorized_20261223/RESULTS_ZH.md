# 固定 Hepta phase 系统的批量 forward：Colab 实测与独立验收

## 已经得到的结果

在同一 Colab CPU 进程、同一组既定模型和输入上，保留完整中间轨迹的 NumPy 批量实现，在 batch 32 和 128 分别达到 **11.76497×** 和 **31.19576×** 的原标量实现吞吐比。**batch 1 反而慢 90.1192%**：原实现 6.10552 ms/row，批量实现 11.60776 ms/row。所有 54 对计时均保留，独立读取器从原始整数纳秒记录重算了这些汇总。[独立审计][audit]、[完整原包清单][archive]

这里闭合的是固定系统的批量前向实现及其功能资格。本轮没有实现或测量新的 VJP、没有优化器更新、没有重新训练、没有选择新 checkpoint，也没有得到模型质量提升证据。原先训练对照中的正负结果保持原样。[冻结协议][protocol]、[冻结科学源码][science]

![全部配对计时](evidence/cloud_benchmark/forward_timing.png)

图左展示每档全部 18 对逐次计时，每条线连接同一个既定 case 的两种实现；菱形是全部记录的汇总。图右灰点是逐对比值，菱形是**总耗时之比**，不是逐对比值的平均。红色 batch 1 菱形保留了变慢结果。图和 [54 行原始计时表](evidence/cloud_benchmark/timing_pairs.csv) 均由 [plot_results.py](plot_results.py) 从固定完整原包读取并重算；[plots.json](evidence/cloud_benchmark/plots.json) 记录源与制品摘要。

## 比较对象与固定设计

原实现是 `bridge.py` SHA256 `83af33e9…`，底层三份物理源码固定在 `17568f4011b1947a3731dbc764689244b6ef0ac5`。候选将原逐样本、逐 cell 的 NumPy/Python 工作批量化，保留同一两层、每层四 cell、每 cell 两坐标的系统，合计完整 16 坐标；保持原解析 Call/Risk 通道、稳定小差公式、端点常值延拓、sample-and-hold 层间信息及每宏步两个 RK4 子步。[协议中的来源与物理绑定][protocol]、[候选源码][kernel]

layer 1 使用同一宏步中 layer 0 刚更新的端点 `x-b`，整个子步/阶段内的 drive 保持不变。小差分支仍使用原 `j=2..10` 表达式，未引入另一个近似 channel。输出、参数、全部阶段状态/RHS/斜率使用不可重新开启写权限的字节快照。原逻辑工作计数保持逐 cell/逐样本单位；新增数组调用计数另列，不能把一次批量数组调用等同于一个标量操作。[冻结源码][kernel]

功能资格覆盖全部 3 个 seed（1103、2207、3301）、两个既有 phase arm、epoch 0 与 4，共 12 份事先指定的快照。同 seed 的两份 epoch 0 初态相同，重复关系已核对并披露，没有把它们算作独立实验。真实输入资格使用原 train 存储顺序的首 32 行；正式计时使用首 128 行的嵌套 batch 1/32/128。本阶段只解码 `x` 和 `id`，不读取 target、label、validation 或 test 来选样、选参数或评分。[输入身份][inputs]、[冻结协议][protocol]

## 所有正式计时

每档 batch 包含 3 seed × 2 个已冻结 epoch-4 phase 模型 × 3 轮，共 18 对调用。两种实现各有 9 次先执行、9 次后执行，顺序在运行前固定。每次计时包含输入/参数校验与快照、encoder、整个 phase forward、完整轨迹构建与冻结、decoder；配对调用都完成后才比较和保存结果。[完整原包][archive]、[计时源码][benchmark-source]

| Batch | 配对调用数 | 每实现执行行次 | 原标量 ms/row | 批量 ms/row | 标量总耗时 / 批量总耗时 | 批量墙钟变化 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 18 | 18 | 6.105518944 | 11.607763778 | 0.525985802× | **+90.119200%** |
| 32 | 18 | 576 | 5.492030653 | 0.466812245 | 11.764966995× | −91.500189% |
| 128 | 18 | 2,304 | 5.539358036 | 0.177567669 | 31.195758056× | −96.794436% |

分母是该档全部调用的执行行次，包含相同输入在不同模型和轮次中的重复。ms/row = 该实现总墙钟毫秒 / 执行行次；吞吐比 = 标量总墙钟 / 批量总墙钟。独立读取器与绘图脚本均从全部原始纳秒值计算，没有筛掉慢轮次。[独立重算结果][audit]

| Batch | 标量总墙钟 s | 批量总墙钟 s | 标量总 CPU s | 批量总 CPU s |
|---:|---:|---:|---:|---:|
| 1 | 0.109899341 | 0.208939748 | 0.107645511 | 0.208253642 |
| 32 | 3.163409656 | 0.268883853 | 3.140954243 | 0.265844398 |
| 128 | 12.762680914 | 0.409115909 | 12.612651126 | 0.401943629 |

上表可由 `timing_pairs.csv` 逐列求和复现，原始字段来自原包 `BENCHMARK_RESULTS.json`。[原包精确字节清单][archive]

这是一个进程中的重复、配对实现测量。18 对调用包含重复输入与同一 checkpoint 的重复计时，不是 18 个独立 seed，也不是 18 个独立硬件分配。因此报告全部点和汇总，不生成“独立 seed”置信区间。该结果支持当前批量 forward 有实用加速空间，同时显示单输入延迟没有改善；不能推广到未测 batch、其它 CPU、GPU 或在线完整大模型服务。[冻结计时范围][protocol]

## Setup、预热与实际环境

本次观察到 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0、threadpoolctl 3.8.0。CPU 为 Intel Xeon 2.20 GHz，可用 affinity 为 `[0,1]`；两份加载的 OpenBLAS 库实际均报告 **1 线程**。三项线程环境变量也请求为 1，GC 开启。线程结论来自实际 `threadpoolctl` 观测，而非只看环境变量。[运行前环境][env-before]、[运行后环境][env-after]

`load_context` 边界内记录的 setup 总计 **0.885721980 s**。其中父参考源码导入 0.740911310 s、候选导入与构造 0.006495742 s、checkpoint 解码与验证 0.025424049 s，其余明细见原始文件。这些阶段没有并入稳态耗时比。每个模型在正式轮次前各做一次四行调用，合计六对预热，原标量总墙钟 **0.132298088 s**，批量总墙钟 **0.069354426 s**，也单独保留。[Setup 回执][setup]、[原始计时所在归档][archive]

科学 runner 共 **33.319767249 s**；包含下载、初始化、资格、剖析、正式计时和归档等的 wrapper 总墙钟为 **35.890542941 s**。setup 值只对应记录的加载边界，不代表整个进程冷启动。正式 benchmark 在资格与剖析之后执行，没有声称清空 OS/BLAS 缓存。资源合同为 CPU、600 s、1 GiB 工作文件上限、32 MiB 输出上限；本次仅一个科学请求，运行时/kernel 创建与标准释放各一次，结束后 `cloud_execution_stopped=true`。[公开执行回执][execution]、[原始状态][status]

## 数值资格与独立读取的边界

运行前固定的逐元素规则是 `abs(candidate-reference) <= atol + rtol*abs(reference)`，先检查有限性。直接在同一个 x 上的 channel 四值使用 `atol=2e-14, rtol=5e-13`；动态轨迹及其中端点 channel/slopes 使用 `1e-12,1e-12`；first/hidden/latent 与解码结果使用 `1e-11,1e-11`。端点常值与零导数要求精确相同。[公开冻结容差][protocol]

本次 48 个真实输入完整轨迹 case、16 个合成轨迹 case、276 个 channel 点和 16 个非法输入机制检查的生产者资格全部通过。真实轨迹最大绝对差 **1.1102230246251565e−15**，合成轨迹最大绝对差 **2.842170943040401e−14**；这些最大值落在不同字段，不能用一个统一裸绝对误差替代逐元素规则。最大归一化容差占比为 **0.01257024148**，发生在 checkerboard body、64 步合成例的 stage RHS。该云环境中的直接 channel 比较精确相同；这不是其它环境或整个定义域的逐位等价保证。[独立逐字段结果][audit]

独立读取器源码在结果返回前已公开，SHA256 为 `f10a959c21b80f52913218fbbbcb768996cbc1d46a948040910d081e4871c1a2`。它没有导入候选实现或其存储模块，独立恢复并验证 **903 个内容寻址数组对象、126 个逻辑记录、37,174,016 个重建原始字节**，校验来源、布局、原始字节摘要、完整 case 范围和固定容差，并重算全部 54 对记录的计时汇总，结果 PASS。[独立读取器][reader]、[独立回执][audit]

保留规则需要区分：资格例保存双方完整中间轨迹；成功 timed/warmup 例保存最终数组，以及每个完整 trace 字段的摘要与差异统计；若计时例失败则保存其完整轨迹。本次全量保留的最终数组也通过独立数值复核。独立读取器不会重新求解物理动态、重新测时、重跑异常或写权限测试；这些机制依赖已审源码和原运行记录。不能把“独立重建已保存数组”写成“用另一个求解器再次证明全部物理动态”。[存储协议][archive-protocol]、[独立审计范围][audit]

对象数是原字节去重后的数量，不是独立样本数；它无需与不同 NumPy 环境的本地资格包一致。原 ZIP、所有初态/终态、两层阶段、body/heads 与输入身份都未为追求较大速度数字而修改。[原包清单][archive]、[科学运行回执][run]

## 热点定位与下一步

预定标量 `cProfile` 对 seed 1103、phase_trainable、epoch 4、首 32 行、4 步执行一次。记录到 `_rhs` 2,048 次、`channels` 9,216 次调用，其累计时间分别为 0.357847326 s 与 0.275273610 s。二者是嵌套调用，不能相加；整个 instrumented profile 墙钟为 0.467828460 s，含 instrumentation 开销，不能除以未剖析的候选耗时构造加速比。全部记录位于原包 `HOTSPOT_PROFILE.json`。[完整归档][archive]

本轮通过批量数组运算摊薄 Python/cell 调用开销，并保留同一数值过程；正式速度判断只来自同边界的配对计时。下一项训练工程工作仍是单独实现和验证批量离散 VJP，包括逆 RK4、held-drive 的所有梯度贡献、同宏步层间传递及 encoder/head 梯度，再实际测量训练成本。本阶段没有调用 HIA，不能把本次 NumPy 批量化收益归为 HIA 的速度收益。[科学源码][science]、[冻结范围][protocol]

## 原件与重新绘图

外层原包为 **15,611,819 bytes**，SHA256：

`22feae5ebd8cb1261bc9f41ad879b202f36d04954b8780b0e8ec03c5d7dfbcdf`

其中逐字节保留的 `scientific_results.zip` 为 **15,582,683 bytes**，SHA256：

`4af9f351de20ee836dd0f3d943e9aaaf04108c5633285f5903319adedd341a1d`

由于单次 GitHub blob 请求大小限制，外层原包以两段连续字节发布在固定提交 `a010249a27c561e4bf1950e79f467a35f57c5678`。分段与重组没有重新压缩或改变原科学包、原日志、任何轨迹与计时。[精确分卷清单][archive]、[part01][part1]、[part02][part2]

在仓库根目录，以下命令只读取已有证据，不重复实验：

```sh
python research/ndu_hcsn_vectorized_20261223/reassemble_archive.py \
  --parts-dir research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark \
  --output /tmp/vectorized_forward_results.zip

python research/ndu_hcsn_vectorized_20261223/plot_results.py \
  --archive /tmp/vectorized_forward_results.zip \
  --output /tmp/vectorized_forward_plots
```

绘图入口要求精确外包/内包 SHA 与同一内包的通过审计，输出 PNG、SVG、54 行 CSV 和含输入/源码/制品摘要的 `plots.json`。CSV 使用 LF，SVG 仅做行尾空白规范化；没有重新运行模型、资格程序、物理求解或时钟测量。

[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ce63ce6e619dda8efb192132e5844f83a88e188c/research/ndu_hcsn_vectorized_20261223/QUALIFICATION_PROTOCOL.json
[science]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6cf2ae2059c699c3a797fa520ad16f82a2fa5e5a/research/ndu_hcsn_vectorized_20261223
[kernel]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cf2ae2059c699c3a797fa520ad16f82a2fa5e5a/research/ndu_hcsn_vectorized_20261223/vectorized.py
[benchmark-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cf2ae2059c699c3a797fa520ad16f82a2fa5e5a/research/ndu_hcsn_vectorized_20261223/benchmark_forward.py
[archive-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cf2ae2059c699c3a797fa520ad16f82a2fa5e5a/research/ndu_hcsn_vectorized_20261223/ARCHIVE_PROTOCOL.json
[reader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/725327a07bd5d4e9ce4224fafa3c5bbe15607962/research/ndu_hcsn_vectorized_20261223/audit_forward_artifact.py
[archive]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a010249a27c561e4bf1950e79f467a35f57c5678/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/ARCHIVE_PARTS.json
[audit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a010249a27c561e4bf1950e79f467a35f57c5678/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/independent_audit.json
[execution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a010249a27c561e4bf1950e79f467a35f57c5678/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/public_execution_receipt.json
[status]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25b3051492b5490afcd1874d230afe60a186e38d/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/execution_status.json
[inputs]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25b3051492b5490afcd1874d230afe60a186e38d/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/INPUT_IDENTITIES.json
[env-before]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25b3051492b5490afcd1874d230afe60a186e38d/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/environment_before.json
[env-after]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25b3051492b5490afcd1874d230afe60a186e38d/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/environment_after.json
[setup]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25b3051492b5490afcd1874d230afe60a186e38d/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/SETUP_TIMINGS.json
[run]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25b3051492b5490afcd1874d230afe60a186e38d/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/RUN_RECEIPT.json
[part1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a010249a27c561e4bf1950e79f467a35f57c5678/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/vectorized_forward_results.zip.part01
[part2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a010249a27c561e4bf1950e79f467a35f57c5678/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/vectorized_forward_results.zip.part02
