# R18 cached norm gate：正确性通过，稳定提速尚未成立

本包完成了 **12 次 Colab 同机配对性能运行**：批宽 8、256 各 3 对，运行次序和实现均在执行前冻结，每次建立新状态及新缓存。新增门保持原决策，但本次数据不支持整体稳定提速。完整核验边界和在线循环两种口径，CPU 与 wall 四项指标均出现较慢配对，没有一项满足预登记的“三对全部改善”。

全部结果见 [analysis.json](results/analysis.json)、[cost_analysis.json](results/cost_analysis.json) 和 [原完整归档](results/colab/gate_perf_artifacts.zip)。没有删除慢结果、追加选择性重复、混用不同主机时间，或用资格验证的 shadow 时间替代本次实测。

## 证明与比较范围

对同一不可变整数残差矩阵，缓存每列精确平方范数 u_j；正候选间隔 m 和二值查询平方范数 h 的粗门为：

```text
(ridge * m)^2 > 2 * h * (u_a + u_b)
```

平方三角不等式保证列差平方范数不超过 2(u_a+u_b)，所以粗门通过必满足原严格证书。未全部通过的行执行完整原 decide。zero-RHS、平局、零查询等规则保留。范数、阈值和范围判定采用有界整数或 Python 整数回退，浮点候选解不充当 oracle。

完整证明、原流 Decision 对照和 Fraction oracle 在独立 R18 gate 资格包，冻结源 manifest：

`8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3`。

本次两个 arm 使用同一冻结的 direct_guard.direct_run：

- DIRECT_A：原 fast_guard.IntegerRidgeState。
- TIERED_GATE：已通过资格验证的 norm_gate.IntegerRidgeState，关闭 ShadowWitness。

没有 sparse 状态更新、HIA 调用或新的浮点对照臂。这是固定开发流上的实现成本验证，不提供新泛化、训练质量或 foundation model 能力证据。

## 冻结协议和真实运行身份

[PROTOCOL.md](PROTOCOL.md)、[ORDER.json](ORDER.json) 和 [FROZEN_PERFORMANCE.json](FROZEN_PERFORMANCE.json) 在运行前固定。性能 source manifest SHA：

`6191bf3a27568a94ec7da9b2b26ad4b777b830fd1bec97acfa4ebd73a5ff5b63`。

实际身份与原回执在 [RUNTIME_REQUEST.json](RUNTIME_REQUEST.json)、[PLAN_VALIDATION.json](PLAN_VALIDATION.json)、[runtime_execute_result.json](runtime_execute_result.json)、[runtime_collect_result.json](runtime_collect_result.json)。

| 项目 | 实际值 |
|---|---|
| 新 request | cell-r18-gate-perf-f14e-20261214-v1 |
| Provider / account | Colab / qiqian |
| Provider request | hc-fc845df656ad857e8ea35e7feb5c414ee49b9d40 |
| Adapter job | 797578a5-2e7c-45c5-9fd5-c5bf40638db1 |
| execute supervisor | ROG 1a273d6d16f-10ced-17ae1 |
| collect supervisor | ROG 1a273de819b-10ced-17b82 |
| 最终状态 | compute_succeeded=true；COLLECTED；原 runtime 已 release/reconcile |
| 软件 | Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3 |
| 主机 | Linux 6.6.159+ / x86_64；node bef8ad8912ce；2 个可见 CPU |
| 实际数值线程 | NumPy、SciPy 两个 OpenBLAS pool 均报告 1 thread |
| 路由 / 子进程上限 | 600 秒 / 550 秒 |

最终源码 258986 B，SHA：

`600ff85faa811e4cfa874870ce632a4c1cc6aabc6a6235c245597dca2c560134`。

数据与源码自包含，实验不发网络请求。实际 Colab plan 的 network 是 provider_default。RUNTIME_REQUEST 中 internet_enabled:false 表示没有互联网启用参数，不能解释为 Colab 网络被禁用。

第一次只读 inspect 在 execute 活跃时返回 ACCOUNT_OR_REQUEST_BUSY，见 [原忙状态回执](runtime_inspect_busy.json)。之后观察和收集同一请求，没有替换或重复执行。

## 主结果：全部配对保留

时间为三个完整运行的中位数，单位秒。速比统一为 **DIRECT_A / Gate**，大于 1 表示 gate 较快。中位数之比与配对速比中位数是不同统计量。

| 批宽 | 口径 | Direct 中位数 | Gate 中位数 | 中位数之比 | 配对速比中位数 |
|---:|---|---:|---:|---:|---:|
| 8 | 完整边界 CPU | 21.521076 | 22.167705 | 0.970830 | 0.965485 |
| 8 | 完整边界 wall | 21.702495 | 22.455929 | 0.966448 | 0.961924 |
| 8 | 在线 CPU | 4.133295 | 4.221803 | 0.979035 | 0.979035 |
| 8 | 在线 wall | 4.140021 | 4.295819 | 0.963733 | 0.963733 |
| 256 | 完整边界 CPU | 17.893181 | 18.649298 | 0.959456 | 0.974683 |
| 256 | 完整边界 wall | 18.079018 | 18.922482 | 0.955425 | 0.977889 |
| 256 | 在线 CPU | 0.642127 | 0.925027 | 0.694171 | 0.713452 |
| 256 | 在线 wall | 0.642662 | 0.949382 | 0.676927 | 0.724601 |

CPU 每一对如下；所有 wall 配对值也保存在 analysis.json。

| 批宽 | 口径 | repeat 0 | repeat 1 | repeat 2 |
|---:|---|---:|---:|---:|
| 8 | 完整边界 CPU | 0.965485 | 0.962215 | 1.131174 |
| 8 | 在线 CPU | 0.979035 | 0.881273 | 1.660038 |
| 256 | 完整边界 CPU | 1.002439 | 0.959456 | 0.974683 |
| 256 | 在线 CPU | 1.157262 | 0.694171 | 0.713452 |

不能只选批宽 8 的第三对、批宽 256 的第一对，或换用三次总和来替代预登记结论。当前结论是：数学充分门合格，当前实现的稳定整体性能优势未建立。

## 输出、接受与拒绝核验

独立 [analyze_results.py](analyze_results.py) 验证整个 ZIP、各成员和历史 NPZ 的 SHA，再逐元素比较原数组：

- 12 次运行全部完成，原冻结次序不变。
- 36 个数组、1,123,704 个元素，shape、dtype、值全部相同，差异为 0。
- 每次批宽 8 仍接受 31,199 行、拒绝 15 行；批宽 256 仍接受 31,208 行、拒绝 6 行。
- 原拒绝样本 ID、提案和状态均重新核对。
- 每次 88 次原整数状态重建完整保留，共 1056 次。
- 全部 shadow counters 为 0；基线 arm 的 gate counters 为空。

| 每次 Gate 运行 | 批宽 8 | 批宽 256 |
|---|---:|---:|
| 非 zero-RHS 粗门检查行数 | 31201 | 30849 |
| 粗门通过 | 31182 | 30841 |
| 完整原 decide 回退行数 | 19 | 8 |
| 回退后原规则接受 | 4 | 2 |
| 回退后原规则拒绝 | 15 | 6 |
| 原 zero-RHS 路径行数 | 13 | 365 |
| 列范数 cache 建立次数 | 3941 | 167 |
| zero-RHS witness 数 | 2 | 2 |
| 累计新建 norm 数组 bytes | 851256 | 36072 |

回退不等于拒绝。没有通过充分门的行继续执行原证明，从而保留原有接受。

本数据的 norm 构建和粗门全部走经过界证明的 int64 分支。一般域 Python 整数回退已在资格包核验，不能把未走到的分支称为本次新云性能结果。单个 cache 的 Python 对象与数组估计最大值为 416 B；它不是整个进程 RSS 或所有同时存活对象的总量。

## 完整成本账目

主边界从输入准备之前开始，包含绑定、counter 清零、事件构建、完整输入复制与验证、整个未改动 driver、88 次重建、三数组核验、序列化和 hash。原在线循环是它的子区间。每个 arm 三次 driver 在在线循环之外的成本总和约为 52 秒。

以下是各 arm **三次全部运行的总和**，单位秒，只用于可加和的成本账目，不替换配对结论：

| 在线阶段 | w8 Direct | w8 Gate | w256 Direct | w256 Gate |
|---|---:|---:|---:|---:|
| 整数状态更新 | 1.840269 | 2.047364 | 0.839596 | 1.224696 |
| 候选 copy / cast / solve | 1.574188 | 1.699732 | 0.085171 | 0.109266 |
| witness 建立 | 4.321981 | 5.413016 | 0.194410 | 0.302328 |
| 决策 | 5.460888 | 2.460610 | 0.724856 | 0.622955 |
| 其余在线成本 | 0.507348 | 0.539127 | 0.100235 | 0.146723 |
| 在线合计 | 13.704674 | 12.159849 | 1.944268 | 2.405969 |

Gate 的 norm 建立总计为 w8 0.588280 秒、w256 0.034548 秒，已计入 witness；完整原证书回退总计为 0.016071 秒、0.005186 秒，已计入决策。子项没有重复加和。

w8 的 pooled 决策成本下降，但 witness 及其他阶段增加；三次总和还受到第三对较慢基线影响。w256 也有 witness 增量。原状态更新等未改动算法的阶段出现显著计时差；现有证据没有将其确定归因为频率、环境、解释器或其他原因，不能用猜测排除负面结果。

本次每个基线的决策占在线 CPU：w8 39.40–40.20%，w256 37.07–37.69%。假设决策成本降为零、其余成本完全固定且没有新增 cache 成本，条件 Amdahl 界约为 w8 1.650–1.672、w256 1.589–1.605；完整边界对应约为 1.083–1.104 和 1.0135–1.0137。这些只适用于本次每个基线和上述固定成本假设，不是跨环境或未来优化的普遍上限。

## 生命周期与运输开销

原 [execution](results/colab/gate_perf_execution.json) 与 [compact receipt](results/colab/gate_compact_transport.json) 记录：

| 口径 | 数值 |
|---|---:|
| 完整 child CPU | 240.655876 s |
| 完整 child wall | 243.643708359 s |
| 精确运输重建 CPU | 0.452841460 s |
| 精确运输重建 wall | 0.455917871 s |
| 最外层 wrapper self CPU | 0.966149925 s |
| 最外层 wrapper wall | 244.226351466 s |
| child CPU + 最外层 self CPU | 241.622025925 s |

原 wrapper 的 0.488685478 秒 self CPU 已包含在最外层中，不能再加一遍。最外层计时从第一处 clock 到最终收据序列化之前，不覆盖解释器启动、源码编译、最终 compact 收据写出或 provider/router/provisioning 开销；这些开销不被假定为零。实际 router 生命周期时间戳完整保留。

child ru_maxrss 为 124140 KiB，是内核累计 child-process maximum，不能解释为隔离实验的增量峰值。

原 builder 的 293995 B 入口超出 262144 B 上限；原失败及 preset9 失败均保留。独立 transport 在执行前精确还原 383420 B pack 和 293995 B 原入口，并核对 32 个 pack 成员、3 个 NPZ、12 个 ZIP 成员。实际 Colab 还原成功。不同 zlib/liblzma 版本若产生不同字节会拒绝，不能据本次成功宣称任意版本兼容。

- 原 pack SHA：cfb43a719be9122aceb727c644d78f7a2e8aa9f856f3eaafe6455141cc1198a4。
- 原入口 SHA：bc3b589a84a633083547a0da369a922dce57c50087df58376ea95a2bbea577de。
- 输出 ZIP SHA：6963218c65cfbe5bc14e973c5d48894151df87aae14bd872113ea546ef835b4c。

## 只读复核与新复现

无需重新运行实验即可重算全部数组和统计量：

```bash
python analyze_results.py \
  --archive results/colab/gate_perf_artifacts.zip \
  --execution results/colab/gate_perf_execution.json \
  --transport results/colab/gate_perf_transport.json \
  --expected /path/to/checked-r17-fast/expected \
  --output /new/location/analysis.json

python analyze_costs.py \
  --analysis /new/location/analysis.json \
  --compact-transport results/colab/gate_compact_transport.json \
  --output /new/location/cost_analysis.json
```

新的同协议运行应给定已核验的 R17 fast、R17 direct、R18 gate 目录，以及新的空输出目录：

```bash
python run.py \
  --fast /path/to/checked-r17-fast \
  --direct /path/to/checked-r17-direct \
  --gate /path/to/checked-r18-gate \
  --output /new/location/performance
```

继承材料仍采用已声明的 R16 恢复规则：验证原 9033 B Git blob，在隔离运行副本上追加恰好一个 LF 以匹配历史依赖 SHA；不改原仓库字节或旧 hash。新的云复现应具有独立身份，不得归入本次已 COLLECTED 的请求。

本包关闭“该门是否在完全保留原决策的前提下做过真实完整比较”的缺口。稳定加速、跨不可信 cell 的 norm 绑定、分布式效用归因及模型能力仍需各自的证据。
