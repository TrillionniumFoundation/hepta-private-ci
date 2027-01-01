# 六 actor 连续先验与 prior-only 编辑：已保存结果审读

## 本次实际结论

这次实验给出了一项真正执行过的零梯度、权重级机制消融：只修改派生研究 NPZ 中 prior(12,2) 的 24 个 F32 质量词，两个家族的后验 NLL/Brier 都改善。高 hazard 家族的分类正确率由 0.7294921875 升到 0.771484375；但原名 markov_iid 的家族正确率由 0.818359375 降到 0.810546875，终点正确率由 0.875 降到 0.8125。这些退化不能省略。

连续先验相对 rho=1/128 的预设主指标在两个家族均改善，但没有在所有指标或成本上占优：prior-only 的 latent NLL/Brier 在两族都比 continuous 更好。因而本结果支持“初始质量错配本身是一个可直接编辑的因素”，不支持“连续状态表示天然更优”或“无需训练已修复实际交易模型”。

这是固定合成问题的描述性比较，保留旧质量门、旧 360 秒失败、Pocket 85 条已暴露状态和 production=false；不把本次成功改写为原任务端到端收益闭合。

## 数据和比较单位

冻结源 tree316b63fb6bc367c559f8f76ec169204db55e3463，实际 SOURCE_FREEZE SHA256 42dc9b68609a7f0139639394d2a1fdaf69342fe6876b137e33b6344c790697ce；2019 项绑定在 owner 前后保持原字。

两族均固定发射正确率 p=4/5。markov_iid 的 h=1/8，markov_high_hazard 的 h=1/4；“iid”是继承的族名，不能把 h=1/8 的隐状态误说成独立时间样本。每族 16 个固定新 seed，每个 seed 生成一条原流及完全符号镜像：每族 32 流，合计 64 流、4096 个观察。独立统计单位是 32 个 seed-pair；镜像和同流内时间点不作为新增独立单位。伪随机独立性仍是协议的建模假设。

原 PROTOCOL 的 primary 明确为 per-family paired all-time latent NLL、continuous−rho1/128，且只作 descriptive comparison、无 adoption threshold 或 population claim。协议未预定置信区间、bootstrap 或显著性检验。本文保留原 16 pair/族的值及差值，不追加统计检验，不挑 seed 或超参数。

时序含义也保持原协议：后验 latent 指标在看到当前观察之后评分；pre-observation 指标使用当前观察到来前的信息。continuous.step 在同次调用内返回 forecast 和更新后状态，源证明 forecast 值不依赖当前观察；这不等于本实验曾将预测提前提交到在线系统。

## 六组原始汇总

下表逐值来自原 RESULT.json，没有重算指标。Brier 是原协议的单坐标二元平方误差，不是 PRICE 多类别 Brier。accuracy 是比例；NLL 越低越好。last 的 +∞ 对应原 JSON null 和正的零概率事件计数，没有加 epsilon。

### markov_high_hazard

| 方法 | latent NLL | latent Brier | latent accuracy | terminal accuracy | observation NLL | observation Brier |
|---|---:|---:|---:|---:|---:|---:|
| continuous_uniform_prior | 0.5217746261077365 | 0.16853057573105426 | 0.775390625 | 0.8125 | 0.6761648103307393 | 0.2414095884473617 |
| rho_1_128 | 0.5476554369414088 | 0.1798997603653142 | 0.732421875 | 0.8125 | 0.6793891803809801 | 0.24309637357109082 |
| rho_0 | 0.5513690955438455 | 0.18078810659995603 | 0.7294921875 | 0.8125 | 0.6798608611449068 | 0.24323243680361423 |
| prior_edit | 0.5186261370277433 | 0.16809969135337102 | 0.771484375 | 0.8125 | 0.6749032166025783 | 0.24091073722913445 |
| last_observation | +∞ | 0.228515625 | 0.771484375 | 0.8125 | +∞ | 0.404296875 |
| oracle | 0.5070420598427003 | 0.16536224169811578 | 0.771484375 | 0.8125 | 0.6757503976155079 | 0.24136635175685237 |

### markov_iid

| 方法 | latent NLL | latent Brier | latent accuracy | terminal accuracy | observation NLL | observation Brier |
|---|---:|---:|---:|---:|---:|---:|
| continuous_uniform_prior | 0.420056379524686 | 0.13055030525718678 | 0.8115234375 | 0.8125 | 0.6525294382370737 | 0.22974022875686562 |
| rho_1_128 | 0.42475020697978505 | 0.13270313193107194 | 0.8173828125 | 0.875 | 0.6519124241631663 | 0.22925876449334337 |
| rho_0 | 0.42664653186085466 | 0.13310207138946636 | 0.818359375 | 0.875 | 0.6526891621416188 | 0.22961225708333935 |
| prior_edit | 0.4114684526540759 | 0.1277753422979451 | 0.810546875 | 0.8125 | 0.649815248052198 | 0.22848827322821236 |
| last_observation | +∞ | 0.19140625 | 0.80859375 | 0.8125 | +∞ | 0.3564453125 |
| oracle | 0.3754383436850062 | 0.11685302573366435 | 0.8310546875 | 0.9375 | 0.6327937905723573 | 0.2206415903383693 |


## 改善与退化分别成立

原保存 primary 差值是：

| 家族 | continuous−rho1/128 latent NLL |
|---|---:|
| markov_high_hazard | -0.025880810833672396 |
| markov_iid | -0.004693827455099043 |

原保存 secondary prior_edit−rho0 差值是：

| 家族 | latent NLL | latent Brier | latent accuracy | terminal accuracy | observation NLL | observation Brier |
|---|---:|---:|---:|---:|---:|---:|
| markov_high_hazard | -0.03274295851610215 | -0.012688415246585028 | +0.0419921875 | 0 | -0.004957644542328582 | -0.0023216995744797884 |
| markov_iid | -0.015178079206778747 | -0.005326729091521283 | -0.0078125 | -0.0625 | -0.0028739140894208162 | -0.0011239838551270007 |

据此，高 hazard 的 prior-only accuracy 提高 4.19921875 个百分点；h=1/8 则下降 0.78125 个百分点，terminal 下降 6.25 个百分点。更低 proper loss 与更低 hard accuracy 可以同时成立，不能用其中一个覆盖另一个。

continuous 对 rho1/128 在 h=1/8 的 all-time/terminal accuracy 也退化，observation NLL/Brier 略差；在高 hazard 中则改善这些 all-time 指标、terminal 相同。所有 high-hazard 组的 terminal 汇总相等，只是这批样本上的汇总事实，不能倒推出逐条动作一致。

prior-only 的 latent NLL/Brier 在两族都优于 continuous，而 continuous 的 accuracy 略高。这不是成本相同的竞技，也不构成对未知新市场的泛化证明。特权 oracle 的 NLL/Brier 优势说明正确概率结构仍有价值；高 hazard 中其硬类别恒选当前观察的结论另由结果后解析证明给出，不从经验汇总猜测。

## 真正改了哪些词

原 rho0 输入 NPZ SHA256 为 31d4d2fd20fe24928562aeed4f61c537e48df5657b5e09442c5ded56e336c877。编辑只改变 prior 这个 (12,2) F32 数组的全部 24 个词；实际假设支持点、transition、emission、readout、regime_prior、reset 都保持原字，rho 仍为 0。没有创建不存在的 log_weights 字段，也没有拟合 p/h。

新质量由原支持点的固定 nearest-grid Voronoi 量化器对连续均匀先验作 pushforward，再各半分给两个符号、逐项转 F32。它在新输入生成前确定，没有使用真实 p/h 或标签选择质量。

派生 NPZ 的实际 SHA256 为 2c2ce06f49c76137d70f5a10ecdafc1516a6fe739250b9b9f50e8bf4518f0c53；这是独立研究 NPZ，不是 Pocket adapter。原格式 stage/reload 和 finally restore/reload 都成功，保存 rollback 明确 restored=true，恢复 NPZ 与原 parent 字节一致；不把这种 Python 文件回滚称为 HIA 原生参数事务。

原证书保存了实际初始 F64 质量和，不把 log/exp 后质量和伪装为精确 1：

- actual_F64_initial_mass_sum_exact：1152921504606847023 / 1152921504606846976。
- 对同一 12 格支持、归一化后实际 F64 初始质量相对于理想推前质量的 TV：8416267250288096377 / 1237940039285380325364989952。
- 归一化存储 F32 质量相对于理想推前的 TV：3919129805 / 576460746934714368。
- 最大单词绝对 F32 质量舍入差：5 / 2147483648。

以上均抄自保存证书，没有重新做质量计算。这些 TV 只比较同离散支持上的质量；连续参数测度与离散参数测度并不由这些值证明接近，也不是 posterior 或整条路径误差证书。


## 实际计算、存储与回滚成本

这次走正常 HeptaRuntime ROG CPU 回退。优先检查的正式云路由没有取得能保存本合同完整单文件 joint 的合格生命周期：当前公开 parser 不广告旧 RESEARCH128MiB，private CPU600 的子进程单文件限制和 public direct 输出上限也不满足原完整证据要求。未改 profile、拆分伪装或走未广告旁路。此处复述冻结协议的路由依据，不对当前所有云可用性作扩大判断。

owner 的实际 cgroup 为 1 CPU、memory.max=1073741824、nice=15。冻结硬范围 science360秒、总390秒、H外层420秒；这些上限不是消耗值。

| 已保存计账项 | 实际值 |
|---|---:|
| worker 到 RESULT 墙钟 | 13.465760951999982 s |
| worker 到 RESULT CPU | 12.60703625 s |
| worker 经最终 fsync 墙钟 | 13.531005221997475 s |
| worker 经最终 fsync CPU | 12.661782656000002 s |
| owner 含 admission/spawn/import/cleanup，打包前 | 14.053887705998932 s |
| owner terminal 写入前总墙钟 | 14.440603429000475 s |
| root 已读取的外层 stdout 所报含最终 fsync 总墙钟 | 14.444114968 s |
| 主 continuous.step | 4096 |
| 主三组离散 bank.step | 12288 |
| 主 exact oracle.step / last.step | 4096 / 4096 |
| 原运行内 reference bank.step / oracle.step | 12288 / 4096 |
| 原运行内主 metric streams / reference metric streams | 384 / 384 |
| 实际 continuous 分支更新 | 14374952 |
| 已保存 continuous state / 记录数 | 4160 / 64 |
| Python Random 构造 / randrange 调用 | 32 / 4096 |
| 实际 getrandbits 调用 / 申请位数 | 7346 / 24005 |

以上主运行计数 entered/completed 均相等；当前 saved-only 审读没有再执行这些调用。零梯度并不等于零计算：连续动态状态、积分表、三组离散模型、特权 oracle、独立参考和持久化都在实际 CPU/墙钟中计账。

主 continuous 完整 trajectory joint 为 93,717,504 B；全部 11 数组 payload 为 96,867,840 B。这是输出证据大小，不等于模型的 live RAM。最终完整科学 ZIP 为 99,459,657 B，SHA256 1d901aa15070ecbe943cb27402f6bccc77e9cd9c6a5e47b23172e29d5121b593。owner 真实完成 cleanup/reap，原 2019 绑定前后相同。外部 H 终态和全归档独审由 root/Shadow 单独保存，不用 OWNER_TERMINAL 自报代替外部终态。

源预先规定不同 actor 本来就有不同的状态/算法/计算成本，当前总耗时不是逐 actor 等 FLOP/等墙钟比较。不能由这批总耗时计算未经协议定义的“连续状态更高效”结论。

## 已保存 checker 的范围与本次审读范围

原 SAVED_CHECK accepted=true，核查了 4160 个保存 joint 的身份、有限性、非负性、质量、严格 readout、镜像以及所有 64 条记录；原离散 bank 使用不同的概率域参考，oracle 使用独立整数参考。它明确没有重新计算 continuous.step、Beta 积分表或参数协方差，也没有给出 64 步连续递推相对于理想数学状态的完整误差界。原 765 个短流数学资格没有重跑或升级。

保存的最大 absolute errors 包括：baseline joint 4.385380947269368e-15、baseline readout 1.942890293094024e-15、continuous normalization 2.220446049250313e-16、continuous readout 0、metric 4.440892098500626e-16、mirror 2.1316282072803006e-14、oracle 0。本文只是引用这些原结果，不把它们当成此次又做了一轮独立数值核验。

本次独立 saved-only 审读完成了：

- 69 份原文本与原 scientific MANIFEST 的逐字节大小/SHA 核对，包括 64 条记录及 RESULT、SAVED_CHECK、prior 证书、rollback、STARTED。
- 64 条记录的 family/pair/mirror/seed 顺序与预定身份核对；读取已存 entered/completed 计数一致性，不重新生成观察。
- RESULT 与 WORKER_TERMINAL 的调用计账一致性、ACTUAL_EXECUTION 与 OWNER_TERMINAL 内嵌对象一致性。
- 完整记录的传输 ZIP 逐 member CRC 与 SHA 核对；不重算任何 metric、oracle、DP、模型或随机数。

传输子包为 107243 B、71 成员，SHA256 04b576d92869815395746224fc483ba429fab8ad5cf14a152198c0aa26263a2b；71 份文本原字共 502290 B，其中 64 records 共 333006 B。它包含上述 69 份原文本、原 scientific manifest 和新 transport manifest，**不包含 99 MB 的完整 joint 科学 ZIP，也不替代后者**。

本 Git subtree 的 raw_text/ 保留这 71 份精确原文，报告及 safe receipt 另放根目录。H capability nonce 不进入此公开树。根节点另并入科学源、完整 freeze、owner/worker/outer receipts 和独立全归档审查，避免重复 RESULT。

## 对下一步 Agent 规划的直接约束

prior-only 对 rho0 是最清晰的固定支持质量干预：它证实这批样本的一部分差距可由初始质量编辑减少。它不能单独定位 continuous 与网格的差距，因为两者同时改变支持、积分、状态表示、递推数值和成本。rho1/128 则是参数假设质量的 redraw，不是交易或 First-Passage/Reset 的语义。

优先保留“改善概率损失”与“改善硬动作/收益”两个不同目标。在 h=1/8 中若目标是 accuracy 或 terminal accuracy，这个 prior-only 编辑没有达到目标；若目标是这批数据的 NLL/Brier，它达到了描述性改善。未来是否采用必须另绑未暴露评价数据及任务门，不能从本次选择有利指标作为新准入标准。

高 hazard 的 oracle-last 恒等及受限单终点 NDU 上限，见独立 POST_RESULT_HIGH_HAZARD_ORACLE_AND_NDU_ZH.md；它们是结果后解析解释，不是新预注册假设，也不否决概率校准、停止或真实收益建模的后续工作。
