# 分化可识别性资格实验：实际结果

固定条件下，私有任务头与任务条件参数 bank 的逐步参数、预测和优化器状态完全一致；改变时钟、衰减或有效函数类则产生可测差异。这项结果校准比较方法，没有证明七类角色的必要性、最优分化数或 RSI。

## 执行与输入身份

- HeptaRuntime Colab，qiqian，自有 CPU runtime，实际 accelerator=NONE；collect 已确认释放。
- 请求 `hepta-differentiation-043f-20261208-v2`，wrapper SHA256 `f5adbc06515492978a03977323f018867661a017b0603c7d531e3e3efc63762f`。
- Python 3.13.18、NumPy 2.3.5；初始 NumPy 2.4.6，按冻结 requirements 安装 2.3.5。
- 冻结 PLAN `184dec7fe81506bd68c51ac38dd229960b7aeea2d2903e02368f8c3c67027560`；完整方法和源身份见 [METHODS.zh-CN.md](METHODS.zh-CN.md) 与 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。
- 分化 13 项回归测试全部通过，0 skip/xfail，子进程 0.849 秒；完整分化实验子进程 7.613 秒。包括依赖安装和另一项研究的 wrapper 为 16.786 秒。
- 同 job 的 switching 是独立 exact-math 研究：6 项测试 0.131 秒、实验 0.067 秒；不计入本研究模型案例、训练任务或 13 项测试。

首次 337 KB 未压缩 wrapper 在 allocation 前被源码大小限制拒绝，没有训练。第二次只压缩传输包装为 93,691 字节，所有执行源 hash 不变，未改任务、seed 或算法。原件与两次控制收据均保留。

## 真实 Python/NumPy producer：每个 rank 内完全一致

| 参数化 | 每头参数 | 每臂总参数 | seed 数 | 每 case 事件 | 最大参数/预测差 |
|---|---:|---:|---:|---:|---:|
| Dense | 10 | 70 | 3 | 84 | 0，字节一致 |
| Rank 1，同因子块 | 8 | 56 | 3 | 84 | 0，字节一致 |
| Rank 2，同因子块 | 14 | 98 | 3 | 84 | 0，字节一致 |

九个 case 共 756 个 paired events、1,512 次真实 SemanticComponent.propose。每步检查所有头的参数、全域诊断预测、更新前后损失、数据摘要和 bundle 身份，未激活头不变。此处直接运行仓库 Python/NumPy 实现，不是 Rust daemon 或真实 agent 产品路径。

bank 将七份独立参数放入同一容器，没有跨任务参数绑定。结论约束从存储布局或组件标签推导必要性的论证，不能推广成任意参数共享都等价。

每 case 每臂 provider 84 次、输入 672 行、propose 84 次；训练 head forward 252 次，另计诊断 forward 595 次。Dense/rank1/rank2 的活跃参数写入分别为 840/672/1,176，资源只在相同 rank 的两臂内比较。三种 rank 之间参数量不同，不据其损失排序。

task ID 是两臂共同拥有的显式路由信息，没有学习角色识别器。16 点 panel 就是训练抽样的完整有限域，不是独立 held-out 泛化测量。feature backend 是公开声明的 identity encoder。

### Owner 成功、持久化和回放

合法的三语义、四确定性、全 frozen 七角色 plan 全部 committed、state_applied=true、requires_recovery=false。三语义 logits 等于真实最终 head 预测，SQLite 的 bundle/partition、steps=1、observations=1 一致；四数值组件 dot=23、calls=1。首次执行 provider 3 次。

关闭再打开 SQLite 连接，七个同请求回放同一成功收据，state/sequence 不变，provider 为 0 次。恢复是同一 OS 进程的新 SQLite 连接，不是 native daemon 或新进程冷启动。候选参数用于新建冻结 component 的 probe，没有生产 adoption 或真实七功能学习结论，VERIFY 没有代替独立 EVAL。

## AdamW 独立代数参照：全部九组

九个 case 共 1,890 个 paired events。公平两臂每步全部参数、m/v、local step、预测和损失均字节一致。这是新增 NumPy 数学 reference，不声称 Hepta 生产路径已有 AdamW。

负对照的定义是破坏等价条件，不是要求它更差。下表为完整有限域最终 MSE：

| seed | 顺序 | 私有头，局部时钟 | 公平条件 bank | 仅全局 bias 时钟 | 仅全局 decay | 全局零梯度更新 |
|---:|---|---:|---:|---:|---:|---:|
| 17 | round_robin | 2.36337194 | 2.36337194 | 1.40228295 | 2.60989128 | 1.25120546 |
| 17 | blocked | 2.36721108 | 2.36721108 | 1.56782553 | 2.61880597 | 1.56957668 |
| 17 | imbalanced | 2.41940033 | 2.41940033 | 1.95965657 | 2.58126163 | 1.67106302 |
| 29 | round_robin | 2.44262192 | 2.44262192 | 1.51309039 | 2.68047314 | 1.33716316 |
| 29 | blocked | 2.44031560 | 2.44031560 | 1.60877288 | 2.67894966 | 1.59724318 |
| 29 | imbalanced | 2.38435601 | 2.38435601 | 1.89540873 | 2.55677322 | 1.56756116 |
| 43 | round_robin | 2.35299569 | 2.35299569 | 1.39142412 | 2.60423298 | 1.24605300 |
| 43 | blocked | 2.35947774 | 2.35947774 | 1.56465003 | 2.61472085 | 1.56106219 |
| 43 | imbalanced | 2.32658023 | 2.32658023 | 1.80980694 | 2.51791821 | 1.47898611 |

- global_bias_step_only：最终 MSE 相对公平臂变化 -40.87% 至 -19.00%。
- global_decay_only：最终 MSE 相对公平臂变化 +6.69% 至 +10.82%。
- global_dense_zero_grad：最终 MSE 相对公平臂变化 -47.06% 至 -30.93%。

全局 bias 时钟与 dense-zero 在九组中降低误差，全局 decay 提高误差。它们是另一优化算法的效果，也可同时施加到私有头和 bank，并不反驳相同更新规则下的布局等价。没有筛选方向或事后调参。

每个 AdamW case 每臂参数数 35，选中梯度坐标 5，梯度输入行数 1,680、训练 forward 420，另计全头诊断 forward 1,477。实际优化器工作量如下：

| 规则 | moment 标量更新 | decay 标量更新 | 未激活权重变化事件 |
|---|---:|---:|---:|
| 私有头，公平 | 2,100 | 1,050 | 0 |
| bank，公平 | 2,100 | 1,050 | 0 |
| 仅全局 bias clock | 2,100 | 1,050 | 0 |
| 仅全局 decay | 2,100 | 7,350 | 210 |
| 全局零梯度更新 | 14,700 | 7,350 | 210 |

这是代码实际更新计数，不是延迟、FLOPs、能耗或显存基准。None 梯度与零张量梯度的差别属于算法比较条件。

## 解析负对照

| 设计 | 名义参数数 | 设计矩阵秩 | 最优 MSE |
|---|---:|---:|---:|
| 共享线性头加 task-ID 偏置，无任务×特征交互 | 11 | 11 | 4.0 |
| 同一设计补未用零列至 35 参数 | 35 | 11 | 4.0 |
| 正确 task-conditioned block interaction | 35 | 35 | 1.6992204766479385e-31，数值零 |

MSE=4 是七个对称斜率的方差。相同名义参数数不保证相同有效函数类，这种弱 baseline 差距不是七种生物角色不可替代的证据。

另一独立保留诊断使用旧任务 y=3*x0，不含主实验其它公共系数。只更新另一个头 200 次，公平规则保持未选中头斜率 3、旧任务 MSE=0；全局 decay 得到 2.0101548412134673（闭式值 2.0101548412134678），旧任务 MSE=0.979793438373136。这种差异不需要新任务梯度干扰旧头。

## 原始证据复核与结论边界

除原 13 项测试外，结果取回与环境恢复后仅读取已有 artifact：核对 30 份原执行输入、81 对完整 NPY 轨迹、2,664 个包含初始状态的整体状态快照、1,512 份实际成功训练收据、45 个原始预测导出的最终 MSE，以及原 owner 成功回执。该核对没有运行任何模型更新，没有新增样本；详见 [artifact_verification.json](cloud/v2/artifact_verification.json)。这些快照数不是独立任务数。

本研究闭合的是布局比较中的信息、参数化与更新算子匹配问题。七个职责标签不能证明必须存在七种不共享模型。职责、执行模板、独立参数函数与实例数应分别选择，再以真实任务保留、迁移、路由成本和资源约束决定分化度。

它没有比较真实七类功能能力，没有训练语义 encoder，没有验证时序长期状态、真实工具观察训练闭环或下一任务读取 artifact，没有给出最优分化数，也没有 RSI 收益样本。需要下一阶段在真实任务上检验可说明的共享约束、状态隔离、学习规则或容量差异，并与相同能力的普通条件 bank 比较。

## 原件与复现

- [完整云结果](cloud/v2/report.json)，SHA256 `2fea660d7cef438edb44a862c17f14a6c2942f1c08e956b8cf532108792d4520`。
- [完整云原件](cloud/v2/originals.tar.gz)，7,622,313 字节；每步参数、预测、moment/clock、输入、训练收据、owner SQLite 和全部执行源，SHA256 `4ce3d056a1254a67890df30ead059f6566e744269972ce8dca2b7d642a359a25`。
- [原 cloud wrapper](cloud/v2/cloud_source.py)、[载荷](cloud/v2/cloud_payload.tar.gz)、[逐文件载荷清单](cloud/v2/CLOUD_SOURCE_MANIFEST.json) 和 [runtime 控制收据](cloud/v2/runtime_receipts.json)。
- [精确源输入 archive](pinned_inputs.tar.gz)：16 原件、44,010 字节，SHA256 `bbe8fe4c1a8b03fec96ad3d86d259f9468018fcb5c85fea59a595109235f9a89`。不以 16 份源码大文本 diff 发布。
- [METHODS](METHODS.zh-CN.md)、[PLAN](PLAN.json)、[源身份](SOURCE_MANIFEST.json)、[恢复记录](RECOVERY.json)。

```bash
python restore_inputs.py --archive pinned_inputs.tar.gz
python -m pip install -r requirements.txt
python -m unittest test_identifiability -v
python experiment.py --output results-new
python verify_artifacts.py
```

新实验输出目录必须不存在。也可通过 restore_inputs.py --repo-root /absolute/path/to/hepta-private-ci 从已含相同源的分支恢复；每个文件 hash 必须匹配，不覆盖不同内容。生产 adoption 仍为 0。

本地执行宿主随后重建丢失 tmpfs；已完成的云原件始终保存在 Rog。执行源码和数据按原 hash 恢复，手写说明从已保存上下文与原结果重建，不伪称与丢失草稿逐字相同。没有因环境故障重跑科学实验。
