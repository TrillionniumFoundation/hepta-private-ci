# 真实固定算子的 eligibility、教学信号与梯度重构

本轮用 Hepta 真实 NumPy `Model` / 研究 `CfCModel` 完成一次冻结的 Colab CPU 实验。11 个案例均满足预登记判据；结论是 **固定参数下的精确前向敏感度可以重建原 BPTT，diag-SSM 还可压缩成每参数一个导数痕迹；仅保留对角时间传递通常不能精确重建耦合 GRU/CfC 的梯度**。这验证计算机制与误差来源，不证明新学习优势、任务泛化或 RSI。

## 版本与原件

实验源码固定为已发表 PR #8202 的提交 [`60f4d38498221be8083edd5e7ab19b8c7fcc8de8`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/60f4d38498221be8083edd5e7ab19b8c7fcc8de8)，包含该提交的稳定 coarsened NLL。研究 PR 的基底是 main `494689d10dde0883f9140b9ed6c42f1c97833fac`；这不表示数值修复或本研究已合并主干，也不重写旧 bd244 研究结果。

| 原件 | 内容 |
| --- | --- |
| `PLAN.json` | 在首次构造模型前冻结的 11 个案例、全部阈值、三档有限差分、预算与停止条件 |
| `SOURCE_MANIFEST.json` | 9 个实际仓库文件的 Git blob、SHA256、长度及固定提交 |
| `PRE_EXECUTION_SOURCE_MANIFEST.json` | 15 个执行输入文件的 SHA256 与长度 |
| `frozen-source.tar.gz` | 全部冻结源码；包含真实 Python 算子和只读审计的 Rust 合同，16 个成员 |
| `eligibility.py` / `experiment.py` | 可读的研究实现，与执行原件逐字相同 |
| `RESULTS.json` | 云端产生的完整报告，未经改写 |
| `evidence.tar.gz` | 云端原始源码、参数、输入、梯度、trace、stdout/stderr、环境和报告 |
| `control.tar.gz` | CLI plan/execute/collect、资源释放、封装源码、传输与工程记录 |
| `QA.json` | 取回后的只读哈希与数组完整性核对，无新模型执行 |
| `ROOT_REVIEW.json` / `root_review.py` | 主线程独立读取原 NPZ 的复核与原脚本；不是新增 campaign |
| `THEORY.zh-CN.md` | 链式法则、逐算子 Jacobian、解析反例、复杂度与适用条件 |
| `NEXT_MODULE.zh-CN.md` | 由本轮结果支持的最小后续模块；仍是待实现方案 |

关键摘要：PLAN `c706e6158a728198e4aa46c714d1fd4ba096b0bd02c49a6f0b76ca63b20ede4d`；执行前清单 `b1ca63a34296c202fc16fd81ac10f162df2aff1aec37ecb33420954d563bbd18`；源码包 `dc7e9d53ade301f7cf9b7c6a634072ea96d732130bcd1fb4b86b84458462c762`；云端证据包 `6e1bb1273ed8fc829b4743a2f4900ac3eaa11cd733f2a080eac4cdfbedc57b92`；完整报告 `c71244a91a2ab3e86539278d80c24dbb0373618227b574b20a37bdca4bbec21d`。

## 实验如何识别误差来源

六个普通案例为 diag-SSM、GRU、CfC 各两个固定种子 17/29：batch=2、序列长 5、输入和 action 各 2 维、hidden=3、4 个输出类别。使用真实构造函数的初始参数，不训练或调参。三个算子拿到同一时间信息；CfC 的 dt 固定且非负，并同时保留其作为普通输入的作用。

另五个案例是全对角 recurrent GRU 正对照、两步耦合 GRU 解析负例、同参数一步 GRU 正对照，以及同一 diag-SSM 轨迹上的两个不同标签。合计 696 个编码器和读出参数坐标。

每个案例同时保留：真实源码 `loss_and_grads` 的 BPTT；调用真实 `_step` / `_head` 的完整前向敏感度；只将时间 Jacobian 的非对角项置零的近似；适用时的压缩 diag-SSM 导数痕迹。近似臂保留完整即时参数 Jacobian 和同一个真实 terminal 教学向量，避免同时替换反馈、轨迹、损失和参数映射。一般 GRU 的 reset-gate 即时项也可能非局部，不能顺便删去。

独立数值 oracle 对真实 `model.forward` 的 logits 使用另写的普通概率形式 coarsened NLL，只对其标量损失做中心有限差分。所有编码器和四个读出参数组均枚举。相对步长固定为 `1e-4, 1e-5, 1e-6`，每个参数在每一档都须通过；没有选择最好的一档。有限差分不调用生产 backward，完整原 BPTT 也未被研究实现替换。

## 实际结果

| 案例 | 精确编码器梯度最大绝对差 | 对角时间近似的编码器相对 L2 误差 | 三档 FD 全参数最大绝对差 |
| --- | ---: | ---: | ---: |
| diag-SSM / seed 17 | 2.22e-16 | 5.35e-16 | 3.25e-9 |
| diag-SSM / seed 29 | 5.55e-17 | 2.85e-16 | 2.27e-9 |
| GRU / seed 17 | 5.55e-17 | 0.290483 | 9.94e-10 |
| GRU / seed 29 | 2.08e-17 | 0.279547 | 1.45e-9 |
| CfC / seed 17 | 2.78e-17 | 0.137309 | 1.57e-9 |
| CfC / seed 29 | 2.78e-17 | 0.541341 | 7.68e-10 |
| 全对角 GRU | 1.39e-17 | 7.42e-17 | 1.01e-9 |
| 两步耦合 GRU | 0 | 0.316228 | 3.91e-9 |
| 一步同参数 GRU | 0 | 0 | 3.33e-9 |
| diag-SSM / class 0 | 0 | 0 | 3.91e-9 |
| diag-SSM / class 1 | 0 | 0 | 3.91e-9 |

全参数精确重构与 BPTT 的最大差为 `2.220446049250313e-16`。原 BPTT 与三档有限差分最大差为 `3.9075125357612706e-9`，全部 2,088 个数值导数估计通过冻结 `atol=5e-7, rtol=2e-5`。解析重构使用更严格的 `atol=5e-12, rtol=5e-11`。表中的相对误差是梯度误差，不是任务错误率或学习收益。

两步 GRU 的实际状态一直为零，但 `Un[0,1]=2` 仍形成跨时间导数。固定 readout 给教学向量 `(0,-1)`，真实 `bn[0]` 梯度为 `-0.25`，对角时间近似为 `0`；`bn[1]` 都为 `-0.75`。一步同参数案例精确，说明此处失败来自被删除的时间 credit，而非换了前向计算或教学信号。

两个标签的 diag-SSM 编码器梯度 Gram 矩阵恰为 `(9/16) I`，两个奇异值都为 `0.75`，秩为 2。允许任意最佳共同方向和任意正负标量后，rank-1 最佳相对 Frobenius 残差仍为 `0.7071067811865476 = 1/sqrt(2)`。参数、无标签输入和 terminal eligibility 的原字节摘要均相同。该结果只排除这个固定 profile、固定 eligibility、未激活 clamp 条件下的确定性单方向表示；不排除随机扰动加标量奖励、改变 eligibility 或学习新的映射。

diag-SSM 的每参数压缩 trace 与 dense E、原 BPTT 同样一致。普通案例中一份 dense sensitivity 是 576 字节，压缩 trace 是 192 字节；这是指定数组的逻辑字节。报告也列出 BPTT cache 槽位字节，但其中包含 alias 且不含全部对象，不构成进程峰值内存或大尺度速度比较。一般 dense RTRL 的 O(HP) 状态、O(TH²P) 算术成本仍在，不能称它是无代价替换。

## 可微域与计算成本

真实 sigmoid 是 `exp(-logaddexp(0,-x))`，并没有 hard gate clip。优化器中的梯度 clip 未被调用。所有实际 `_step` / `_head`，包括有限差分扰动，都做 preactivation 和饱和诊断。预登记包络的最小余量为：sigmoid 的 `20-max|z|=16.107790519859563`；tanh 的 `8-max|z|=6.3576253076306655`；logit span 的 `20-maxspan=18.58349435646808`。sigmoid/tanh 精确饱和输出计数均为 0。这些是保守诊断包络，不是源码中的分段阈值，也不证明任意浮点参数域的可微性。

| 实际计量 | 数值与组成 |
| --- | --- |
| campaign / 案例 | 1 次；11 attempted / 11 completed / 11 passed |
| 原 BPTT 调用 | 11 |
| `model.forward` | 4,198 = 4,176 FD + 11 BPTT 内部 forward + 11 独立 baseline forward |
| 真实 `_step` | 18,456 = 18,330 FD + 3 × 42 个未扰动序列时刻 |
| 真实 `_head` | 4,209 = 4,198 forward head + 11 forward-sensitivity head |
| 优化器 | `fit_step` 未调用；11 个模型观察到的 steps 均为 0；参数原字节全部恢复 |
| 环境 | Colab sunfo CPU；Python 3.13.18；NumPy 2.4.6；Linux 6.6.159；线程上限 1 |
| 科学 campaign wall | 2.305577341 秒，含本轮审计与写结果开销 |
| 子进程 CPU | user 2.43669 秒 + system 0.038975 秒 |
| 封装 wall / RSS | 2.530907130 秒；子进程 maxrss 39,456 KiB（Linux 指标） |
| provider 状态 | `COLLECTED`；本次自有 runtime/kernel 的 release 已确认；实际 accelerator `NONE` |

上述时间不包含全部资源发现、分配、取回及工程时间；完整事件和成本范围见 `COST.json` / `control.tar.gz`。工具没有提供货币账单，不能从 CPU 秒数推断费用为零。本轮没有新模型下载、GPU、参数拟合或自动重试。一次只读分块下载发生非 JSON remote-helper 响应，随后按同一不可变文件版本重新读取缺失块；这是证据传输重读，没有重跑科学计算，记录在 control 包内。

## 对 Hepta 当前合同的含义

`hepta-plasticity::ParameterGeneratorProfileV3.signals` 本来就是逐 `parameter_id` 的记录向量，每条有自己的 eligibility、modulator 和 learning rate。一个字段为 scalar 不等于整套接口只能广播一个 scalar。共同 update scale 是同一 profile 的缩放候选；Q32 取整、clamp 和信任域另有作用，不能在这些条件被改变后继续套用固定方向结论。

`hepta-neuron` 现有 sparse eligibility 是经过衰减、activation drive 和 L1 投影的活动痕迹；本研究没有证明它等于 GRU/SSM 的参数导数。低维调制向量和 group projection 也不自动提供正确的教学信号。下一模块须显式建立导数来源、参数版本和教学事件绑定，而不是把现有字段重新命名就宣称实现了新学习规则。

近期树突实验支持研究神经元特异的 instructive signal，但没有确定唯一突触算法；e-prop 的精确分解也须与可在线获取的近似教学信号区分。本轮的具体机制、文献限制和原始链接见 `THEORY.zh-CN.md` / `LITERATURE.json`。目前 CfC 仍是仓库研究实现，当前 CellSpec registry 仅允许 GRU / diag-SSM 等既有组合，本研究不改变硬路由规则或认证 ncps runtime parity。

## 复现与工程范围

完整证据已经保留，不需要为阅读报告重新执行。若独立复现，在一个全新空目录解开 `frozen-source.tar.gz`，使用其记录的 NumPy 版本，从该目录运行 `python experiment.py`，并设置 `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`、`PYTHONDONTWRITEBYTECODE=1`。程序先校验 15 个输入 SHA，再 create-only 创建 `results/`；不会覆盖已有运行。原命令、退出码、环境及所有案例前缀在 evidence 中。

发布前只读 QA 核对了 15 个输入文件、69 个结果清单成员和 117 个参数数组；复核 raw gradient 数组与报告一致，没有重新构造模型。按仓库原 AGENTS/justfile 执行最终 `just fmt`，具体选择范围及修改记录见 `FORMAT.json`。本 PR 仅新增研究材料；不改产品算子、Rust 合同、注册表、训练配置或采用门槛。通过这些导数判据，不构成独立 EVAL、生产资格或跨代改进器收益的证据。

初始草稿发布后，主线程独立从原 NPZ 重算全部 696 坐标、三档 FD、压缩 trace、GRU 解析负例与 SVD 下界，结果一致。其原始复核脚本和 JSON 随第二个提交保留；该脚本使用审计时的绝对原件路径，不是新模型运行。追加材料的原件哈希、局部扫描及再次执行同一格式配方的零改动结果在 `ROOT_REVIEW_APPENDIX.json`。
