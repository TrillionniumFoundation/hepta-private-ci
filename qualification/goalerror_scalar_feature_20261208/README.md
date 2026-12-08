# 保留原始来源的 GoalError 标量研究特征

本补丁增加一个明确的新特征空间：完整 1024D FP32 Observation 经原 source-bound GoalError 模型计算，得到保留 raw binary64 位的标量和 Q24 编码，同时继续借用原模型、Observation 与 candidate activation。它关闭的是派生标量缺乏类型化来源绑定的工程缺口；生产模型登记、inference-control composer、当前使用权限、动态预测目标及独立校准仍未完成。

基底为 `bd2442cc15755eb5c79178181706693a638e3a9d`。实际旧模型/特征来自 [真实 encoder 连续性证据 #8208](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8208)，head `d6536c7976af2e99c4bd4483892f4f8d64e7ae39`。本次没有增加 Transformer encoder 前向、训练、actor 执行或独立科学样本。

## 接口与不变量

新增 `ObservedGoalErrorModelV1::semantic_goal_error_feature_v1(observation, candidate_id)`。返回的 `ObservedGoalErrorFeatureV1` 字段私有，不提供反序列化构造，不接受外部 score 或外部 tensor；它首先使用现行 scorer 校验 encoder、base 和原 checkpoint，然后只读取该 Observation 内所指 candidate 的完整 1024D tensor。原 target 是 `actual-executed-program-independent-reference-goal-error`。

接口保留完整不可变模型、Observation 和 activation 的借用。descriptor commitment 包含完整模型 digest 和参数原字节 digest，因此 generation、参数、归一化或目标变化不沿用原特征空间身份。实例 commitment 再绑定 source、tensor、带长度的 candidate ID、raw f64 bits 与 Q24 整数。该 descriptor 是研究性描述，不是已登记的生产模型描述；这些 hash 也不是签名或使用授权。

令 `q = round(2^24 p)`，其中舍入采用最近整数、平局远离零，且 `p` 必须有限并属于 `[0,1]`。乘二进制幂和 Q24 重建可精确表示，故 `|q/2^24 - p| <= 2^-25`。此界只约束编码误差，不约束模型误差、点积误差或校准。原始 FP32 特征从未被裁剪或量化替换。

产品源码仅改四个文件：新增 feature 与 feature_tests 模块，并在既有模块及 crate 根导出类型。不更改任何生产 owner、权限、journal、witness、采用或校准实现，也不增加 Cargo 依赖。

## 实际执行结果

原生执行在 HeptaRuntime Rog 的独立目录完成，Rust/Cargo 1.96.0、nextest 0.9.152、just 1.58.0。使用实际完整源码模块构建，非公式抄写或类型 stub；这是隔离 workspace，不是整个 agentd crate 或全 CI gate。构建 JSON 显示执行二进制 `fresh=false`，SHA256 为 `ec0ac4c88390addf5829ccb1ebcd2581bafc10ceff185b4a5da6c6b7a70c4c7e`。

原 `just test` 入口明确过滤本次两项新测试：**2 个运行、2 个通过、12 个旧测试不运行**，重试为 0。第一项核同数值不同 candidate 的实例身份、保留原对象以及缺失 candidate 拒绝；第二项覆盖有限 logit 尾部、普通值及饱和值的编码界，核同参数不同 generation 即使数值一致也更换 descriptor。测试中 16 次评分属于显式数学/协议 fixture，0 次训练、0 次 encoder 前向；没有把这些 fixture 当作真实任务效果。

随后独立 native 进程只调用 `recover_completed`，恢复 #8208 的既有 Observation 和两个原始研究模型的精确参数，对四个已存在的 head/candidate 组合派生新特征：

| 原 head | candidate | 原 raw f64 bits | 新 Q24 | 绝对编码误差 |
| --- | --- | --- | ---: | ---: |
| `4b38c404…` | left | `3fea8fd77acf4f32` | 13,926,076 | 9.6674968031e-9 |
| `4b38c404…` | right | `3fea9b0efa286048` | 13,949,048 | 1.0882096113e-8 |
| `cb5a129a…` | left | `3fea37355ab91c59` | 13,744,555 | 9.8290130479e-9 |
| `cb5a129a…` | right | `3fea9e32aa22f7eb` | 13,955,477 | 1.8880880304e-8 |

四个 raw bits 均与已发表完成记录一致；原 live-cold 目录的 32 个文件在本次回放前后 SHA256 映射完全相同。新增计算是四次原生 logistic readout，新增 encoder 前向为 0。零 encoder 的依据是已审的 recovery-only 调用图和实际原件不变，不是自报常量。

另用 Python 整数/Fraction 对原 binary64 位计算最近 Q24、精确有理数误差，并独立按原 bytes 重算 descriptor 和实例 SHA256，四例全部一致。该第二算术实现不调用模型，也不是独立任务评价。

## 成本和失败原件

| 阶段 | wall 秒 | 实际子进程 CPU 秒 | 结果 |
| --- | ---: | ---: | --- |
| 初次工具预检 wrapper | 0.055520 | 见每条原始 command | nextest 不在当时 PATH，终止于编译/评分之前 |
| 修复环境后的完整 wrapper | 16.126508 | 各子阶段分别计量 | 完成两项协议测试与四个旧组合回放 |
| release 编译 | 9.207568 | 12.731014 | 新独立 target，构建成功 |
| 两项测试，含 test profile 编译 | 6.861403 | 12.023632 | 2/2，nextest 本体约 0.031 秒 |
| 原件冷读和四次派生 | 0.010740 | 0.005913 | 四个原 bits 保持一致 |
| 原 `just fmt` | 0.105447 | 未独立计量 | 四个 active Rust 文件通过 |
| 原 `just fmt --check` | 0.076149 | 未独立计量 | 通过 |

wrapper 与其内的阶段是嵌套计时，不能相加。部署/传输/工具调用墙钟也没有伪装成计算耗时或账单。两次原生尝试均限 600 秒、CPUQuota 200%、MemoryMax 2 GiB、nice 15。首个失败包、原 stderr、实际计时和终态均保留；第二次只修 PATH 指向已有工具，数值实现、输入、原模型和预算未改。没有安装依赖或新开云 GPU。

## 格式、源码和复现边界

使用真实原 `justfile`、`scripts/format.py`、`just-shell.py`、Cargo edition 与 rustfmt 配置，在只包含本作用域的独立 Git fixture 跑 formatter。原 14 个历史 Rust artifact 的完整 seals 也保留并校验；没有为 active 源码增加豁免。fixture commit `79231e6a130a1a704132b9bb682d635fb4c14a7e` 是本地格式比较基准，不是 upstream Git commit。真实基底由上述 `bd244…` 和文件 Git blob/SHA 固定。

格式后 implementation、两个导出文件完全未改，只有新测试的一处断行合并；原件与最终文件的 token 序列一致。按仓库规则，格式后没有重复运行测试。最终 implementation SHA256：`5f00da5e0cb05c0a7a87ceb9c8b102bbd661c96b98ef2d2e04de93d99ca324cf`；最终测试 SHA256：`d54755a8027bbf5653f78bb7a7aa9b2943a74aef1d642a2211fb67a7e8948f46`。

`validation-originals.tar.gz` 包含两个执行前冻结源码包、计划/源码 manifests、完整成功和失败 command/stdout/stderr、实际终态、原件前后 hash、独立有理数编码复核、原格式输入及格式日志。实际 ELF 留在报告记录的自有 Rog 路径；本包保留可构建源码、锁定依赖、构建原件与 ELF hash，不把整个产品 workspace 编译伪装成已完成。真实旧模型/完整 tensor 与其实际 encoder 前向证据继续由 #8208 的 lossless 原件包提供。

复现时先核 `SHA256SUMS`，再解开冻结 v2 source 包。其隔离 native workspace 内使用原 `just test` 路径与报告中的过滤参数。真实四例回放需要恢复 #8208 的原始资产描述、源码、参数与完整 completed attempt，保持原 digest；`offline_feature_probe.rs` 的执行路径只有 recovery，没有启动 encoder 的分支。

## 仍然明确未闭合的生产链

见 `CONSUMER-BOUNDARY.zh-CN.md`。当前 Neuron V1 接受至多 512D、每坐标 ±8 的 Q24，而两个原 tensor 均为 1024D，且各 29 坐标超界。即使新标量数值落在允许域，也不能据此将它自动当作合法神经输入。

关键约束是 runtime 使用 `max|drive−prediction|` 再推导 confidence/OOD。把同一 p 填入两路会人为制造零误差；本补丁没有这样的路径。新标量有损，不能重建 embedding、错误类型、未来状态、utility 或不确定性。真实 host 还须登记新描述、证明当前来源/模型使用权、提供实际 inference-control dispatch、定义动态预测双方、完成独立校准，并由真实 owner 生成 receipt、V2 binding、journal/witness 与 Canonical 提交。
