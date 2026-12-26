# COOL-MC 权重编程复现：任务性质、反例与数值精度

本包完成了最新 COOL-MC 权重编程论文所保留网络的实际执行：**24 个固定 run、72 个保存阶段、18 个附加性质查询**。Colab 上调用作者原始 Torch forward **412,913 次**，建立并检查 90 个策略诱导 DTMC；没有只重算论文表格。所有阶段的论文舍入概率与准确率都匹配。六处未舍入概率差异另经精确有理数模型检查与独立线性方程求解定位。

最有用的结果是：**提高模仿准确率不保证控制性质改善**。一个真实保存阶段的准确率从 37.8716% 提高到 98.3871%，安全达成概率却从 1 降为 0；作者保留的 best 阶段恢复概率 1。Hepta 的直接编辑验收必须覆盖任务语义、风险和完整父策略比较，不能以训练标签误差替代这些条件。

![固定阶段、附加性质与精度对照](COOLMC_Replay_And_Precision_20261225.png)

来源是 [Dennis Gross 的论文 v1，2026-11-08](https://arxiv.org/abs/2611.11604v1) 及 [LAVA-LAB/COOL-MC 的固定提交](https://github.com/LAVA-LAB/COOL-MC/tree/4788369830edb55a2bed65ca9126dab53d3b4139)。本次执行使用论文作者已经生成的参数；**没有重新运行 LLM editor，也没有用新的 GPT 请求发现这些修改**。本包所称复现是固定参数的执行与性质复核，不是整个代理搜索过程的独立重做，也不是直接编辑对新训练的因果比较。

## 1. 输入与实际执行

固定 213 个上游文本输入，共 1,216,495 B；每份均检查 SHA-256、Git blob 与长度。完整文件清单见 [UPSTREAM_SOURCE_PINS.json](UPSTREAM_SOURCE_PINS.json)。输入包含作者导出的 JSON 参数和 PRISM 模型，但本发布包不复制这些第三方参数或源码。执行器从固定源码 AST 提取作者的 `BCNetwork.forward`、NumPy forward、标签分组与准确率函数，方法体不改；去掉装饰器只为在独立驱动器中装载函数。

| 执行对象 | 实际数量与方法 |
|---|---|
| 原始网络单态 forward | Torch 412,913；NumPy 6,263 |
| 原始准确率评估 | 72 批、527,256 行 |
| 完整 MDP | 6 个构建及 6 次最优性质查询 |
| 固定策略 DTMC | 90 个构建及 90 次性质查询 |
| 参数、状态逐字节相同的复用 | 35 次，独立记录，未算成新 forward |
| 新 LLM 请求、梯度更新 | 均为 0 |

所有性质使用作者 Torch forward。对每个未复用的网络/状态集合，另外比较最前 128 个状态的原 NumPy 与 Torch logits/argmax。非法动作采用上游按名称排序的合法动作后备规则；无动作终态使用模型真正的 row-group 起点，不把 state ID 当成 transition row ID。完整有限正边图也独立分类零、一、介于零和一的达成概率，并保存通向失败区域的路径/循环。

上游的六个图包括 FrozenLake 17 状态、标准 transporter 8,560 状态、stock 14,551 状态、安全 transporter 6,880 状态、三任务 transporter 16,496 状态和更严 fuel-5 安全模型 272 状态。它们是论文有限合成模型；`stock_market` 名称不表示真实行情或收益测量。[完整执行计数](replay_v2/SUMMARY.json)、[全部阶段](ALL_RETAINED_STAGES.md)。

## 2. 保留的失败与泛化检查

`rq3_transporter_safety_deepseek-v4-pro_s2` 的三个固定阶段如下。此处“best”仅指作者保存文件名，未根据本次结果重新选择参数。

| 阶段 | 数据集模仿准确率 | 安全达成概率 |
|---|---:|---:|
| step1 | 37.871600% | 1 |
| step2 | 98.387097% | 0 |
| 作者保存 best | 37.887413% | 1 |

图分类给出同一零概率结论，失败路径保留在原执行证据中；发布聚合保留其计数与 canonical JSON hash。另一个固定 seed 的 step1 概率为 0、step2 恢复为 1，这个正向改善也保留。没有剔除失败阶段来制造“所有编辑都成功”。

18 个预定附加性质查询中，标准 transporter 六个 best 网络各检查三任务和 fuel-4 安全性质：其中两个网络在两个新性质上均为 0，而对应 MDP 最优概率为 1，共四个可达目标的失效。另六项 fuel-5 检查的 MDP 最优概率本来就是 0，不能将它们写成权重编辑失败，更不能靠编辑承诺突破环境不可能性。所有查询和最优参考逐项保留于 [ANALYSIS.json](ANALYSIS.json)。

这为 Hepta 的状态表示、First-Passage/Reset 和 Continuation Q 提供了具体检验方式：从修改后的动作构造完整闭环状态转移，再检查终止、继续、费用和风险性质；仅检查每个算子的单步解析值或标签准确率还不够。

## 3. 六处概率差异：精确检查后的结论

首轮完整重放中，六个 FrozenLake best 网络的概率与作者未舍入导出值相差约 1.22×10⁻⁵，但舍入表格一致。为区分网络行为差异与求解器误差，后续固定全部 18 个 FrozenLake 阶段的已保存动作，识别出 5 种不同策略，并进行 17 次 Storm 查询及 10 次独立 Fraction 线性方程求解。后续没有再调用网络、修改参数或重跑 editor。

5 种策略在原 PRISM 的精确有理数模型中，都达到同一个精确最优概率：

\[
P^*=\frac{68523329}{83337029}=0.8222434831460095\ldots
\]

精确策略值与独立线性求解一致，所有状态的 Bellman 违反数为 0。当前默认浮点 MDP 最优查询给出 `0.8222309208337081`，较精确值低约 `1.2562312301e-5`；固定策略的默认浮点查询误差只有约 `4.5e-15` 或 `8.6e-15`。这表明**当前默认最优性求解的停止精度确实可以产生同量级偏差**，本例五种策略的真实最优性没有发生退化。[精确检查协议](precision_v1/PROTOCOL.json)、[执行摘要](precision_v1/SUMMARY.json)。

作者历史未舍入值为 `0.8222313071917768`，与精确值相差约 `1.2175954233e-5`。未取得作者当时的完整求解器设置，因此没有把当前可复现的数值机制冒称已证明的历史唯一原因。当前模型的 exact PRISM 概率、默认 binary64 行系数和求解器残差分别比较：原浮点行不自动成为精确随机核，不能将其行归一化误差写成已经成立的概率模型距离。

对 HIA 的直接意义是：收益差小于验收器数值不确定区间时必须拒绝作出改善判断；应优先用精确离散结构或外向舍入区间定位判定，而不是继续修改正确的权重来追逐数值噪声。

## 4. 真实成本与完整执行链

| 阶段 | 科学/驱动 CPU 秒 | 依赖子进程 CPU 秒 | 墙钟秒 | 结果 |
|---|---:|---:|---:|---|
| 初始 replay v1 | 2.168048 | 单独子项未在失败摘要记录 | 11.582905 | 缺 `deprecated`，0 个网络 forward |
| replay v2 | 216.604025 | 1.496303 | 222.491973 | 24 runs、72 阶段、18 附加查询完成 |
| precision v1 | 0.843587 | 2.470974 | 4.933813 | 5 策略精确概率、18 阶段身份完成 |

v1 初始打包 287,452 B 被 262,144 B source 上限拒绝，未产生科学执行；同一来源换为紧凑打包后才执行。执行中缺少依赖所造成的失败保留，v2 明确固定 Storm 1.12.0、Deprecated 1.2.18、wrapt 1.17.3 的 wheel SHA，并只安装到当前任务目录，没有升级系统环境或自动解析不固定依赖。三项正式 Colab 请求都已 `COLLECTED` 并确认释放，见 [CLOUD_LINEAGE.json](CLOUD_LINEAGE.json)。

v2 环境为 Python 3.13.18、NumPy 2.4.6、Torch 2.14.1+cpu、Storm 1.12.0，一颗 CPU，峰值 RSS 504,460 KiB。provider 排队、传输与回收不是上述科学 CPU 时间，不能把这些数字转换为新的 editor 速度优势；本次根本没有运行新 editor 搜索。失败、安装、检查成本均保留。

## 5. 可复现入口

取得固定上游提交到本地目录后，使用本包的准备器核对全部输入。准备器无网络请求，不覆盖已有输出目录，也不执行作者代理。执行器仍可能下载其明确固定的三份公开依赖 wheel；模型与参数必须来自核对后的上游输入目录。

```bash
python prepare_inputs.py upstream --checkout /absolute/COOL-MC-checkout --output /absolute/new-inputs
mkdir /absolute/new-replay-work
cd /absolute/new-replay-work
python /absolute/this-package/replay_v2/replay.py /absolute/new-inputs
```

后续精度检查直接消费该 replay 的 `REPLAY_EVIDENCE.zip`，无需再运行网络：

```bash
python /absolute/this-package/prepare_inputs.py precision --checkout /absolute/COOL-MC-checkout --archive /absolute/new-replay-work/REPLAY_EVIDENCE.zip --output /absolute/new-precision-inputs
mkdir /absolute/new-precision-work
cd /absolute/new-precision-work
python /absolute/this-package/precision_v1/precision.py /absolute/new-precision-inputs
```

新执行的时间、ZIP 元数据及其整体 hash 会不同，应保存为新回执，不能覆盖本次已冻结回执。本文的 `INPUT_MANIFEST.json` 绑定本次原始精度输入。准备器对保留原始 artifact 的重建还另有逐字节资格记录。

本包包含自写驱动器、协议、所有阶段聚合与输入 hash；没有第三方原始网络权重、Hepta checkpoint、私有世界或 provider 会话凭据。上游检索未发现可适用的仓库许可文件，故以固定外部输入方式复现，不将第三方实现复制进本仓。

## 6. 已闭合与继续项

已完成：作者保留网络实际执行、全部阶段和失败复核、非法动作/终态 row 语义、附加性质区分、FrozenLake 精确数值差异检查、三条 Colab 释放回执。它们支持“任务性质验证是权重编程的必要环节”，并给出了可复用的独立检查实现。

继续项：新 GPT/REA 搜索过程本身的复现、Hepta 完整时域与全局 NDU 多预算优化、实际部署的多 owner 原子修改/回滚、未见新世界与未来市场成熟标签上的质量比较。COOL-MC 的有限合成控制任务不能替代这些验收项。
