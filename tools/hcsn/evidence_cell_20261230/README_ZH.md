# HCSN 连续证据细胞：审阅入口

本目录保存一次**先发布协议、后执行**的微型手写程序验证：直接填写 HCSN 参数，使细胞对带噪二元观测积累连续状态；仅修改时间偏置，比较较快和较慢的证据更新。两个模型已保存为 NPZ，并由新的 Python 进程实际加载消费。

每个模型只有 **520 个 F32 参数槽**：212 个 core 槽、308 个 readout 槽，其中分别只有 10 和 12 个非零值。另有两个 F64 theta 谱/权重数值。计数来自已保存 NPZ 的实际数组，不把零槽数量解释成学到的知识量。宽度为 4、只有 1 层；输入是显式 numeric32，只有第 0 个输入坐标参与计算。它不是语言 foundation model，也没有证明全模态输出、电脑或手机操作能力。

## 1. 先看哪些文件

| 目的 | 文件 |
|---|---|
| 查看事先固定的参数、种子、评分、消融和对照 | [PROTOCOL_ZH.md](PROTOCOL_ZH.md) |
| 核对所有权重如何直接填写 | [model.py](model.py) |
| 核对评价代码与真实调用计数 | [qualify.py](qualify.py) |
| 了解单层实数稳定性、时钟与读出合同 | [MATHEMATICS_ZH.md](MATHEMATICS_ZH.md) |
| 查看独立首跑前审查 | [PRE_RUN_REVIEW_ZH.md](PRE_RUN_REVIEW_ZH.md) |
| 查看全部逐例、基线、身份与发布包的独立复核 | [POST_RUN_REVIEW_ZH.md](POST_RUN_REVIEW_ZH.md) |
| 阅读包括退化和弱于基线情况的完整结果 | [RESULTS_ZH.md](RESULTS_ZH.md) |
| 机器读取全部文件、权重、来源和运行身份 | [MANIFEST.json](MANIFEST.json) |
| 解析压缩逐例文件的逻辑文件名和原始哈希 | [results/INDEX.json](results/INDEX.json) |

五份预固定来源发布在 commit [`6db5d453977ac0d1445e3c9a9498f82e23d2b3bc`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6db5d453977ac0d1445e3c9a9498f82e23d2b3bc/tools/hcsn/evidence_cell_20261230)，运行前后 SHA256 完全一致。README、结果说明和 manifest 是首次结果产生后的整理文件，不回写预固定协议。

## 2. 模型身份与能力边界

两种细胞的唯一数值参数差异是四个 `blocks.0.time.bias`。fast 与 slow 的请求内部时长分别为 .5、.05；F32 存储后实际为 `0.49999999973896286` 和 `0.05000000100632844`。两者均从各自合法初态运行，没有把 fast 的运行中状态重贴为 slow。slow 的 parent 字段只记录构造来源，不代表已经完成生产环境的分裂、迁移或自主激活。

| 对象 | 身份类型 | 完整身份 |
|---|---|---|
| fast | model_id | `b2e5bdf69d22b41e42096befbd30e651df3a7a994190ab19d62104f39ba90c25` |
| fast | core_id | `63d66a84c3724647b62e382c83ce8bc7ed467259c2f16c5d328505e33bf151f1` |
| fast NPZ | SHA256 | `2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187` |
| slow | model_id | `6129d400e269cbb75e6289c7be4d20db1777003d4fe2cf886b71164d842d49f6` |
| slow | core_id | `27ea00cc4cde9967e4d70606f488df66cc25a24dbfe1b415b754bd99640d1003` |
| slow NPZ | SHA256 | `7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316` |
| 两者 | runtime_id | `2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0` |

模型配置声明七族输出接口，但仅 PRED、CTRL、ACT 的三对行非零，另外 22 个输出槽为零。**三对行复制同一个二分类分数**，不能计作三个独立任务能力。读出不读取 theta、receipt、标签或时钟；`exact_receipt=False`。theta 虽实际更新，本面板没有证明它对预测有贡献。

本面板的路由器由外部提供真实任务族：static 选择 slow，其余两族选择 fast。**这是已知任务族分工，不是自主路由或任务识别**。权重构造没有读取样例和标签，但路由器已知族的信息条件必须一并披露。

## 3. 完整首跑概况

全部 768 条轨迹包含每族 128 个共享噪声的镜像对，即 256 条轨迹。每条为 64 次观测加一次全零查询；评分目标仍是第 64 次观测对应的潜在真值。所有方法统一使用零分预测 -1，零分次数另计。

| 方法 | static | markov | forced_switch | 总体正确数 |
|---|---:|---:|---:|---:|
| HCSN fast | 188/256 | 202/256 | 238/256 | 628/768 |
| HCSN slow | 250/256 | 154/256 | 132/256 | 536/768 |
| 已知任务族路由 | 250/256 | 202/256 | 238/256 | 690/768 |
| EWMA fast | 190/256 | 206/256 | 238/256 | 634/768 |
| EWMA slow | 250/256 | 156/256 | 124/256 | 530/768 |
| 已知过程 Bayes | 253/256 | 204/256 | 256/256 | 713/768 |
| 最后一次观测 | 168/256 | 212/256 | 192/256 | 572/768 |
| 多数表决 | 253/256 | 139/256 | 1/256 | 393/768 |
| 清空 fast 全部连续状态 | 128/256 | 128/256 | 128/256 | 384/768 |
| 清空 slow 全部连续状态 | 128/256 | 128/256 | 128/256 | 384/768 |

fast→slow 总体修复 76 条、损失 168 条，另有 460 条两者正确、64 条两者错误。静态任务获益，动态任务明显退化。fast 总体低于匹配 EWMA，已知族路由低于已知过程 Bayes；Markov 样本中最后一次观测高于本 HCSN。不能从静态族的成功推断无回归编辑或普遍优越性。

统计单位是镜像对，逐对差异已保存；没有将三个复制头或两个共享噪声镜像用于虚增独立样本数。全部机械检查通过只表示流程和指定执行一致性通过，不表示语义 foundation model 已达标。

## 4. 实际调用与 HIA 边界

| 实际执行部分 | 次数 |
|---|---:|
| 主面板观测前向 | 98304 |
| 主面板正常查询 | 1536 |
| 主面板清空查询 | 1536 |
| 主面板合计 | 101376 |
| 两个独立 NPZ 冷进程 | 130 |
| HIA 对照的 NumPy 参考前向 | 130 |
| HIA 对照的原生后端前向 | 130 |
| 全部进程的模型前向合计 | 101766 |
| 原生 export 调用，另一层计数 | 2080 |

两个冷进程分别实际消费 65 个事件，模型身份、输入及全部数值记录匹配。HIA 与 NumPy 在 fast/slow 各 65 个完整事件上逐位一致；每个 profile 有 1040 次实际 export 调用。比较包括输出、features、boundary、ready、theta、时钟及 receipt。完整逐事件证据在 [QUALIFICATION.json](results/QUALIFICATION.json) 和两个 `COLD_*.json` 中。

HIA 只执行三角仿射状态更新，矩阵投影、非线性系数及 readout 仍由 NumPy 执行。实际调用的库 SHA256 为 `b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1`，对应源码 SHA256 为 `f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f`。编译回执保留其编译时的历史状态；本轮是否执行、执行多少及有限输入一致性由本轮回执记录，不回写为全语言或后端精化证明。

## 5. 运行和文件清单

本次为 CPU、Python 3.12.16、NumPy 2.3.5、x86_64，三组线程环境变量设为 1，没有 GPU、梯度或外部 LLM。UTC 开始/结束为 `2026-12-31T02:21:35.504855+00:00` / `2026-12-31T02:22:49.750712+00:00`；退出码 0，exec session 98245。真实命令、进程身份与五份来源前后哈希见 [EXECUTION.jsonl](results/EXECUTION.jsonl)。

`results/` 共 **11 个文件，1114718 字节**：

| 文件 | 字节 | 用途 |
|---|---:|---|
| `QUALIFICATION.json` | 553075 | 全部汇总、配对、HIA 及冷消费索引 |
| `EPISODES.jsonl.gz` | 449862 | 全部 768 条逐例记录的无损压缩 |
| `COLD_FAST.json` | 37310 | fast 新进程的全部 65 个数值记录 |
| `COLD_SLOW.json` | 37310 | slow 新进程的全部 65 个数值记录 |
| `COLD_INPUTS.npy` | 16768 | 冷消费与 HIA 对照的固定 65 个输入 |
| `evidence_slow.npz` | 6900 | 实际保存并冷消费的 slow 权重 |
| `evidence_fast.npz` | 6838 | 实际保存并冷消费的 fast 权重 |
| `INDEX.json` | 3784 | 文件、逻辑名称、压缩与哈希映射 |
| `EXECUTION.jsonl` | 2292 | 进程起止、命令、来源不变记录 |
| `STDOUT.log` | 579 | 原始成功退出输出 |
| `STDERR.log` | 0 | 原始空错误日志 |

QUALIFICATION 中引用的逻辑文件 `EPISODES.jsonl` 以 gzip 形式发布。解压后为 2595435 字节、768 行，SHA256 为 `9fe41d3abc058b5f520db97cfba8e56b8598bb4ea9c24fb884cb7121b324e890`；INDEX 明确对应关系，原始未压缩文件也仍在执行目录保存。MANIFEST 绑定所有发布文件及已记录的来源/运行身份；它不包含自身哈希，以避免循环定义。

本目录另提供仅消费固定结果的绘图脚本，不运行模型或重新生成样本。在仓库根目录可重现科学图：

```bash
python3 tools/hcsn/evidence_cell_20261230/plot_results.py --output /tmp/hcsn_evidence.png
```

图像属于结果展示，不改变协议或样本。本轮已经生成的分享图保存于 Library deliverables，未作为运行时源码嵌入项目。

这一轮没有因为结果不利重新执行。若今后研究无标签时钟选择或其他方法，应另立协议与输出目录，保留本目录的全部结果，而不是将其回填为本次预固定方法。
