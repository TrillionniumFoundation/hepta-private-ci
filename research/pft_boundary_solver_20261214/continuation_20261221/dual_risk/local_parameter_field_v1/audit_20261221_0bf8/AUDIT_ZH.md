# PFT、Hepta Neuron 与 HIA：最新分支证据审计

审计日期：2026-12-21（America/New_York）。PFT 研究内容固定于 `research/pft-dual-risk-20261221-95e8` 的 `5a2bee2f68a8856541198d034a680ea313cf9aad`。这是范围明确的最新源码、原始数值记录与集成路径审计，不宣称逐行审阅组织全部仓库或完成全仓测试。

## 结论

最新研究已经超过“只有理论或单进程模拟”：有两个物理 CPU 节点共同求解同一 33-cell 凸问题的实际记录，有经过真实子进程崩溃检查的单主机参数库提交账本，也有真实 HIA 批量整数核。它们分别完成了系数分解、提交一致性和有限数值执行问题。

这些结果尚未组成高效、无中央协调者的完整模型训练系统。当前两 owner 实验冻结 backbone、q/s、支撑和目标，在控制器统一发送共同乘子的条件下求解 33 个标量；模型调用为零。控制器保存完整 q/s、组织分区、更新包围区间并归约结果。该实现是两个物理 worker 的分解计算，控制平面仍集中。研究账本是单主机 SQLite，尚未接生产 owner/adopter。HIA 核功能正确，但本次同进程比较仍慢于 NumPy。

主干和研究分支应分别报告。研究分支有更强的实验，不能因主干状态文档较保守而忽略；研究分支的实验也不能自动成为主干已部署能力。

## 1. 本次新做了什么

`recompute_saved.py` 读取七份已发布原始 JSON，逐份核对固定 SHA-256，独立计算最终 33 项损失、原坐标能量与驻点残差，比较两 owner 与中央系数的 binary64 表示，汇总九轮控制器成本，并重算 HIA 六个基准配置的中位数与比值。它不导入或调用旧求解器、模型、HIA ELF、远程 worker 或原审计脚本。

本次只读复算实际成功；结果在 `SAVED_RECORD_RECOMPUTATION.json`。在线账本部分核对的是保存记录中的 300 条通过标记、8 组、19 个唯一 PID 和8个退出标记的一致性，没有重跑数据库崩溃试验。HIA 部分核对的是保存数据及算术，没有重新执行 native。公共回执的内容可复核，但本脚本没有独立认证私存的 H 作业原始身份。

完整 checkout 中可运行，输出路径须不存在：

```bash
python3 -I -B recompute_saved.py --output replay/SAVED_RECORD_RECOMPUTATION.json
```

本次从 GitHub connector 获取固定提交的原始 UTF-8 内容并通过 `--source-bundle` 读入；没有重新生成原始科学数据。脚本默认从其上一级 `local_parameter_field_v1` 读取原始文件，支持在完整 checkout 中重复只读复算。

## 2. 两物理 owner 的实际进展

来源为 [decentral_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/decentral_v1)。硬件准备记录为 ROG 和 ai395 两台不同设备；控制器源码也明确将两份请求派到这两个主机。原执行有18个唯一 owner作业、九轮，以及中央参考和只读分析各一次，均有确定终态。

固定问题为

\[
\min_{a_i\ge0}\ E(a)=\sum_{i=1}^{33}\frac{a_i^2}{2q_i},
\qquad F(a)=\sum_i\operatorname{softplus}(s_i-a_i)\le\alpha.
\]

当 q_i>0、alpha>0、F(0)>alpha 时，强制性和严格凸性给出唯一原变量解；Slater 条件成立。给定共同乘子 lambda>0，每个 cell 解

\[
g_i(a_i)=a_i/q_i-\lambda\,\operatorname{sigmoid}(s_i-a_i)=0.
\]

因为 g_i' = 1/q_i+lambda*p_i*(1-p_i)>0，局部根唯一；局部系数随 lambda 单调增加，总损失随 lambda 严格下降。只要分区完整且不重叠、q/s固定、每个贡献只计一次并使用同一轮乘子，局部归约与中央问题等价。预先给各 owner 分配固定局部预算通常增加约束，未必等价。

本次从保存系数重新计算：

| 指标 | 只读复算 |
| --- | ---: |
| 坐标数 | 33 |
| 两 owner 与中央系数 | 全部 binary64 表示相同 |
| 共同乘子 | 0.5182627665376849 |
| 总损失 | 0.050241206436746594 |
| 原坐标能量 | 0.14124691277532248 |
| 最大驻点残差 | 1.951563910473908e-18 |
| 普通浮点原对偶差 | 1.1102230246251565e-16 |

浮点下界/差距没有区间误差包围；小浮点残差不等于实数层面的严格数值下界。数学等价性依赖上述明确假设，不能扩展为非线性 backbone 联合更新、异步训练或全参数恢复。

| 成本范围 | 原始记录/本次复核 |
| --- | ---: |
| 18 owner 内部 CPU 总和 | 0.323551232 秒 |
| 18 owner 内部墙时总和 | 0.7452639003749937 秒 |
| 中央内部 CPU / 墙时 | 0.150659494 / 0.3109495211392641 秒 |
| 九轮实际窗口，含轮间间隔 | 257.150 秒 |
| 九轮墙时之和，含回执发布 | 207.106 秒 |
| 72 个 H 调用墙时之和 | 290.565 秒 |
| H 序列化请求 / 响应 | 1,400,545 / 716,974 字节 |
| 标量请求 / 输出 | 51,302 / 144,810 字节 |

H 调用存在并行重叠，墙时和不是端到端时间；API 序列化大小不是网络线上的实际字节数；中央内部时间没有 H 编排，不能把二者相除宣称算法慢或快多少倍。可确认的是，这个实现的启动和回执成本远大于标量数值计算。它每轮启动新进程，尚未比较持久 worker。此次没有模型调用、第三质量面板读取或候选安装，也没有隐私保护或安全聚合结果。

## 3. 在线提交账本的完成边界

[online_commit_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/online_commit_v1) 已实现 exact Fraction 风险 b/错误概率 eta 预占、同操作幂等、bank revision CAS、payload/head/回执原子提交和未知结果查询。保存结果包含300/300检查、8组、19个真实spawn子进程、8个预定os._exit(71)触点；本次保存记录核对一致。

一致性保证属于单一数据库的事务范围。条件有效的统计评估、真实 backbone/分布/支撑对应、评估前未偷看数据，以及生产 artifact owner 的发布和运行时采用，均不由账本的 COMMITTED 或 digest 相等证明。多个数据库、对象存储、多个写主或网络分区也没有通过这个单机试验。

对总体风险的推论需要每次评估满足条件错误接纳界，并使用同一固定分布和字段类别；本版拒绝扩大支撑相交，以保留组合风险的可加上界。更换 backbone、重新定义字段或让支撑重叠，需要新的组合分析。原风险 b/eta 不因换 operation、owner 或新账本自动获得可重复预算。

## 4. HIA 功能与成本

[prefilter_batch_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/native/prefilter_batch_v1) 已把单 query 对最多33中心的整数距离循环放入HIA机器码，一次FFI完成。原资格974个整数oracle情形及12个ABI情形通过，合成32条功能记录通过；不确定或异常时回退原F64。

同进程全门外比较，所有三轮都保留，本次重新从样本计算中位数：

| 行数 | 批量HIA / NumPy | 批量HIA / 单对HIA |
| --- | ---: | ---: |
| 1 | 4.245999 | 0.757400 |
| 8 | 8.609700 | 0.667411 |
| 64 | 3.861967 | 0.659987 |

批量减少了FFI次数，但没有相对NumPy的速度收益。首次SSA build拒绝仍保留。不能用后来的build成功改写首次失败，也不能把“比旧HIA快”表述为“比基线快”。

[operator_profile_v2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/native/operator_profile_v2) 对既有暴露轨迹给出了包含观察成本的分解：observation 内 backbone 约89.38%，完整head约9.22%。原未开该观察器的固定科学轨迹中，field仅0.012368239230/4.173826224869秒，约0.2963%；同轨迹、其他成本固定且field完全免费时，加速因子上限仅1.002972093。该上限是条件算术，不是新实测加速，也不是对所有任务的普遍界。

HIA当前有价值的部分是明确算术、类型/资源合同、native ABI、版本绑定和可重放执行。大规模训练效率还需要实际浮点向量/GEMM、attention、内存与设备后端及完整路径比较。有限scalar binary64实验或整数门核不能代替这些能力。

## 5. 已冻结但在本提交没有正式结果的任务

[shared_backbone_batch_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/native/shared_backbone_batch_v1) 的递归目录含源码、协议、独立静态审阅和五项准备检查；没有正式run结果。

它冻结Pythia-14m、64个既有128-token前缀、B=1/8/32和三轮轮换顺序；总225次paired backbone/head、617行、78,976输入tokens。它计划测同一CPU配置吞吐，设1GiB、120秒H外层和90秒子进程限制，不更新模型或候选。五项准备检查没有导入Torch或调用模型。其状态应为“已冻结、未见正式执行结果”，不能报成已测性能。后续提交若新增结果，应单独引用新身份。

## 6. 产品接口与最新研究之间的缺口

本次读取的产品主干身份：

| 仓库 | 固定main身份 | 与此任务直接相关的状态 |
| --- | --- | --- |
| hepta-private-ci | `95db28a351a65fe6b274d38c3eac8ad2213c71f8` | Rust Cell/权重编辑/统计/候选/分片接口存在；PFT最新分支实验需明确接线 |
| Hepta | `5d680b82367d77337b17fabf0f61dec6d2edb057` | 有直接机器码与有限native selfhost；普通Agent/持久存储/传输仍有hosted owners |
| hepta-runtime | `7771c16975141de0769036582182255dce990163` | Rust MCP、可选Python helpers与12项HIA工具；更新源pin不等于实际安装升级 |
| Trillionnium-Chain | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | main不是最新HIA候选；不能当现成训练结算生产层 |

此外读取Chain HIA候选 `feature/chain-hia-native` 的 `5c2631ba6723e8b65d683e365fe61103370c8771`；其 `config/consensus-mainline.json` 中 runtime/work qualification/production candidate/public testnet/release 仍为false。这里只审核训练集成与功能状态，没有开展密码分析。

可复用现有接口如下，均固定于上述hepta-private-ci main：

- `codex-rs/hepta-neuron/src/weight_edit.rs`：冻结特征的仿射最小范数row-QR候选，feature≤256、outputs≤16、constraints≤512；需要真实feature/decoder与parent绑定及后续质量评估。
- `codex-rs/hepta-neuron/src/head_learning_contract.rs`：Q24输入、i128 Q48未正则化Gram/RHS，feature≤64、actions≤16、rows≤65536；精确样本ID去重；相同encoder/schema/normalization/units/objective/prior/generation才可合并，只有action顺序可显式重排。全局prior必须加一次。此模块没有网络传输或求解器。
- `codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs`：2..16 logical owners的solver→publisher handoff，绑定metric/layout/batch/boundary/parent/dataset；host须独立检查线性primal/metric-dual与实际非线性forward。
- `codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs`：f32/f64分片，每片≤64MiB；验证完整内容与layout，不把字节身份当作tensor数学语义。
- `codex-rs/hepta-agentd/src/shared_terminal_cell.rs`：真实train/publish/load/predict接口，但限定同主机、单支持根的terminal tabular profile，不能当作通用文本SFT已经接通。

`docs/learning/ALGORITHM_STATUS.md` 的global closure属于DOC-3D文档合同；`docs/STATUS.md`明确source/activation/efficacy分开，不能将“文档closed”当作训练系统已经完成。相反，主干较低的能力级别也不能抹掉本次核验的研究成果。

## 7. 原目标剩余的具体事项

| 事项 | 已有基础 | 仍需的直接证据 |
| --- | --- | --- |
| 高效分布式求解 | 两物理节点、固定33-cell等价 | 常驻worker/真实通信/同质量完整成本，与强中央基线比较 |
| 动态参数场学习 | 固定backbone的局部场及系数求解 | backbone变化、支撑相交、分布漂移下重新验证可辨识性与风险组合 |
| 去中心化控制 | 确切分区及共同乘子回执 | 无单一控制器时的cohort一致性、旧结果拒绝、完成判定与故障恢复 |
| 生产采用 | 参数分片、publisher、selection、CAS与研究账本 | 同一候选贯穿真实输入、评估、发布、加载、使用与回滚 |
| HIA效率 | 真实整数核、严格回退和功能比较 | 主要计算路径的浮点/向量/设备实现与端到端等质量收益 |
| 泛化与独立模型 | 受约束有限实验 | 未参与选择的新任务、旧能力保留、非IID多用户与独立部署结果 |

高维统计合并还需计入Gram的二次空间/通信、RHS、全局样本去重和表征对齐成本。不同encoder产生的坐标不能直接相加；各cell独立求得的权重通常不能简单平均成全局ridge解。把原始数据换成统计量也不自动构成隐私保护。

下一项性能工作应针对已测主要成本及真实调用生命周期，而不是以更多整数门微基准替代训练。下一项系统工作应把已存在的候选/分片/owner接口与研究参数库明确衔接，并保留其不同的风险和采用语义。上述工程结果和新的数学命题应继续分别验收。
