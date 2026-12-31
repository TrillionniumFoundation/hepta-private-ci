# 当前研究状态矩阵与下一轮检验边界

**固定截止：b648eab6a6f50d3cd557733480c1595c17cb6bdb。** 本文不追随之后的新头。早期固定版本的“未执行／UNKNOWN”保留为历史；后来的结果只能更新相同来源、合同和实际身份。

本次深度分三类：CTMC R5 原始 ZIP 的独立字节／已存算术核对，regime panel 全部原记录的独立重聚合，以及后续分支原文／已发布结果读取。最后一类不是本次重新执行的完整科学或 native 资格。15 份当前资料重新核对了文本 Git blob、长度与 SHA，清单见 [CURRENT_RESEARCH_STATE_SOURCES.json](CURRENT_RESEARCH_STATE_SOURCES.json)。本次新增科学、模型前向、native、provider 调用均为 0。

## 一、任务质量仍有明确阴性结果

| 分支 | 实际结果 | 当前结论 |
| --- | --- | --- |
| 原 regime panel | 2,560 条记录、1,280 镜像 pairs、14 个方法；新四族平均准确率比 base 高 3.3203125 个百分点，但旧 Markov／高 hazard 门失败 | 不采用。31,019 项独立检查确认原件、重聚合与原阴性结论一致 |
| Dense64，512-pair look | 10,240 条记录、5,120 pairs；Markov／高 hazard 有限门通过，但 forced、Markov→static、新四族 NLL、总体准确率失败 | 增大假设集合改变了退化位置，没有闭合全门；按冻结序贯规则停止 |
| B/R renewal，128-pair look | 2,560 条记录；Markov、static→Markov、新四族准确率、总体准确率失败；新四族 NLL 改善约 0.01224075 | 密度预测质量与终端动作正确率不同，NLL 改善不替代原门 |
| R128 正分支 Q61 | 正性／Hilbert 条件下的全有限观察串 L1 包络；4,114 次 CPU 参考状态更新 | 是数值稳定性进展，不能消除上述 F64 任务质量失败；整个 B/R/gate 有零分量，不能直接继承正分支收缩 |

原 panel 的 Markov、高 hazard 相对 HCSN fast 分别为 −4.6875、−3.90625 个百分点。高 hazard 比 base 多对两个样本也不代表原参考门通过。全部十族计数和限定见 [REGIME_PANEL_INDEPENDENT_REVIEW_ZH.md](REGIME_PANEL_INDEPENDENT_REVIEW_ZH.md)。

Dense64 的 forced 为 848/1024，HCSN fast 为 964/1024，差 −11.328125 个百分点；Markov→static 为 986/1024，base 为 1008/1024，差 −2.1484375 个百分点；总体相对 base 为 −0.95703125 个百分点，新四族 NLL gain 为 −0.00478931763。依据：[冻结 DENSE64_LOOK512_RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/research/hcsn_rsi_continuation_20261231/ndu_exact/DENSE64_LOOK512_RESULT.json)。

Renewal 直接编写 17,322 个 F32 字段，包含原 168 个字段、B24、R128 与 evidence gate；实际 F64 结果仍为 base 2158/2560、renewal 2148/2560。Markov 相对 fast、static→Markov 相对 base 都为 −5.46875 个百分点。失败不能归因于尚未采用的 Q30／Q61 数值实现。依据：[renewal 原结果说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/research/hcsn_rsi_continuation_20261231/renewal/README_ZH.md)。

原 panel 用 128 个独立 seed clusters／族计算同时界，两个镜像不是两个独立样本。11 个比较各 alpha=1/220，总 alpha=0.05；族内半径约 0.29030231，总体下界约 −0.08320790，不能证明两百分点级总体非劣。Dense64／renewal 有各自冻结的 13 项、三个 look 的误差分配，不可把后来的 look 挪用为原 panel 置信度。它们是已知任务族的新 seed 检验，不是未见任务分布的普适性证据。

## 二、实际决策算子已前进，不能继续统称“只有设想”

| 层次 | 已发表资格 | 尚未证明 |
| --- | --- | --- |
| 有限 Bellman | 6 模型×5 质量×2阶段×4深度＝240 条条件；完整／剪枝各 240，对照独立完整 alpha；K=1、两隐状态、两终止动作、h≤3 | 一般多状态、任意 horizon、世界模型正确性 |
| Integer Bellman native | 520 owned +6 build-native＝526；另有 6 次非原生 Core VM；1,968 返回节点、1,480 质量更新及拒绝缓冲核验 | 自然任务收益；status 15 暂存可变，不能称所有失败都整块原子 |
| 九态 lattice stopping | 1,226 字节直接编写 head；p=3/4、hazard=0、c=1/64；中心准确率 27/28、期望观察 39/7、value=393/448 | 高 hazard 修复或相同三次观察预算收益 |
| Stopping native | 103 owned +12 build-native＝115；另有 12 Core VM；43 次 owned 拒绝保留整块 mutable buffer，含一次新进程数值转移 | 冷数值转移不是 durable Cell frontier 恢复或物理动作 |
| 生产只读消费 | 两个真实 DatasetIndependent stopping head 的同一原 owner 比较、普通 CLI 与原 workspace 资格已发表 | 给定律建议不等于独立评估、选择、adoption 或 RSI 收益 |

本次读取资格说明，没有重跑 native 或再次打开这些 native 全归档：[Integer526](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/research/integer_mass_bellman_native_qualification_20261231/README_ZH.md)、[额外 Core VM 账目](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/research/integer_mass_bellman_core_vm_accounting_20261231/README_ZH.md)、[Stopping115](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/research/lattice_stopping_native_qualification_20261231/README_ZH.md)。普通 CLI 的范围见 [两 artifact 消费合并记录](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2cefb344f9221dcc8770f89ca0ee71655b34803e)。

已知静态律下，393/448 对三步基线 413/512 的同完整 episode 目标差为 253/3584。双方扣同一单位观察费用，但候选允许更多观察；不能改称“相同三次观察预算的提高”。固定费用区域和静态律也不能外推至实际会变的任务。精确编译 action field 已有价值，外部世界是否符合模型仍须独立证据。

## 三、CTMC 从有限点推进到固定锚点的时间域包围

下表 R7–R10 属于 CTMC 时间界，不能与 stationary_rate／physical_clock 同编号目录混淆。

| 阶段 | 已有结果 | 解释边界 |
| --- | --- | --- |
| R5 state_generator | 唯一首次 ROG 科学执行，12 cases／36 点全过；本次原 ZIP 63,101 项独立检查通过 | 固定点资格。旧 unknown_popen_return 是 controller 源码分支，不是一次 observed UNKNOWN CTMC 科学执行 |
| R7r2／Colab replica | 理想 CTMC：六 fine 通道通过，六 coarse 绝对 majorant 拒绝；实际 replica 原件保存 | 上界失败不是实际误差超门的下界；另一旧 UNKNOWN 身份仍独立 |
| R8 signed-time | 六 coarse 通道上界均拒绝，768 centers／384 cells | 是实际阴性结果，不是 source-only |
| R9 signed-refined | 四通道通过、两个负漂移拒绝；466 新 jets、768 centers／384 cells | 更细的界有实际进展，两个失败仍保留 |
| R10 local-time 保存算术 | 原 R9 已存区间的六 coarse 通道、768 cells 全过 0.02 | 新增的是已存界组合，0 新 jets／ODE／field／轨迹 |
| R16 uniform arithmetic | 实际 ROG，12 科学门、13 wrapper 门全过；Q48／Q512 数值包围与六个 R10 通道组合通过 | 关闭固定 R5 代数的算术衔接，不等于任意状态或动态输入状态闭包 |
| R17 state_clock_transform | 理论、源码、静审已发表，科学运行 0 | 36 transforms、9 renewal、45 F64 vectors 是计划数，尚非实际结果 |

原 R5 完整范围见 [CTMC_RAW_INDEPENDENT_REVIEW_ZH.md](CTMC_RAW_INDEPENDENT_REVIEW_ZH.md)。R16 不能再写为尚未执行：原 [science/RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/tools/hcsn/ctmc_uniform_arithmetic_20261231_r16/results_v1/raw/science/RESULTS.json) 为 83,371 字节，SHA-256 为 12d0ecfc946c0592cbd70f452f2f2c5df5dabdf80edfb88d083c63187f3ba1e1。本次核对了实际文本 Git blob，未重算原系数生成器。

R16 的六个 coarse 组合界约为 0.019679166164608378、0.018305728052308728、0.017382880151544607、0.016315284034289913、0.015177404774172391、0.014471315575795886，均低于 0.02。uniform numerical bound 最大约 coarse 5.1402e−12、fine 1.9206e−11，均低于 1e−10。原运行没有新生成元、powers、轨迹、金融／ODE 或梯度训练；它处理冻结存储算术，并复用已存理想比较界。

原 science through-result 约 0.35061 秒、完整 runpy 0.36522 秒、wrapper terminal 0.62661 秒是嵌套时钟，不相加。单 CPU、192 MiB 地址上限、256 MiB cgroup 是实际合同，不是通用性能优势。

早期 SAVED_SUMMARY 的“归档 pending”已被同版本后续保管材料补充：[PRESERVATION_STATUS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/tools/hcsn/ctmc_uniform_arithmetic_20261231_r16/results_v1/PRESERVATION_STATUS.json) 报告 12 分片、40 成员及完整检查通过，大输入引用固定 R10 Git 原件去重。本次没有再次解压这 12 分片；不能把阅读已发布保管结果称作我们的独立全包核验。

原纯 CTMC 对任意近边界初态／小时间的全域承诺仍有既有反例。固定锚点上的时间界不改变另一个量词下的失败。应分别声明初态域、时间域、理想过程误差、存储算术误差、运行时状态承接。

## 四、R17 还有明确的实际运行门

R17 在固定实轴读出 L、dx、dxx、dshape、dscale、Robin，并保持物理不应期 h 构造事件测度、均值、二阶矩的 Laplace 读出。二阶矩不是方差变换；稳定变换读出不是任意输入下的精确有限维 streaming closure。见 [JOINT_TRANSFORM_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/tools/hcsn/state_clock_transform_20261231_r17/JOINT_TRANSFORM_ZH.md)。

现有 [静审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b648eab6a6f50d3cd557733480c1595c17cb6bdb/tools/hcsn/state_clock_transform_20261231_r17/SOURCE_MODEL_STATIC_REVIEW.json) 未见固定面板数学阻塞，但明确要求外包实际设置／读回 CORE=0，核完整 receipt／stdout 尾端后的 runpy≤60 秒，核 wrapper≤120 秒、来源、分片预算、权威终态和收集。driver accepted 不能代替这些门。

SOURCE_STATE 中旧的 review pending 字段不能抹去后来的静审；静审完成也不能代替科学执行。本次未为此启动新 provider 任务。

## 五、对既有七族与后续研究的含义

这批工作落实原七族、11 roles、17 bindings，不构成新 taxonomy，也不证明七个独立内核均已上线。

| 既有 family | 可沿用的进展 | 剩余证据 |
| --- | --- | --- |
| Perception | 同一 observation 字节／编码供所有候选消费 | 合成二元 panel 不能代证自然多模态表示 |
| Memory | 完整 belief／历史，精确质量与数值界 | exact fact memory 可为 gain=1；不能一律严格收缩 |
| Prediction | NLL、posterior、CTMC 时间读出分开核验 | 预测密度到动作收益、动态输入承接 |
| Control | 有限 Bellman／停止 field 已有 CPU、native、真实只读 consumer | 已知律最优性与外部价值不同 |
| Action | 有来源的停止建议 | 原 owner 的真实 action、effect receipt、独立外部动作时钟 |
| Verification | 完整失败、配对、协议、误差与资源尾端 | 有限门不冒充总体非劣，源码不冒充执行 |
| Learning | 直接编写／精确编译可以产生候选 | 独立 outcome／delayed correction、当前性、采用与回滚；belief forward 不是参数学习 |

下一轮先用已保存 regressions 做描述性归因，然后冻结新候选、独立 seed、全部主比较和停止规则。不能事后挑一个强 baseline、更改旧门，或用单个成功消融替换失败主候选。

| 要区分的问题 | 最小对照 | 失败条件 |
| --- | --- | --- |
| 模型律不匹配还是数值误差 | 同一冻结 F64／部署字节配对；已知生成参数 oracle 仅诊断；保留 Markov、高 hazard、forced、两方向 regime | 原主门仍退化；更精细算术不能消除模型错设 |
| NLL 与终端目标是否一致 | 同一前缀保存 predictive NLL、当前状态 posterior、动作，主指标事前冻结 | NLL 改善但动作主门失败，仍拒绝采用 |
| Gate 切换迟缓或误触发 | 冻结 gate-on／gate-off 机制消融、完整族与镜像 pairs | 修一个方向损另一个；禁止读 family 标签、真 hazard、seed 或未来观测作输入 |
| 自适应观察是否只多用预算 | 固定完整 episode utility／单位费用，另列期望和尾部观察数／最坏时间 | 更换 objective／费用、隐去延长观察成本、超时后仍提交 |
| 已证明算子是否有实际系统价值 | 同一原 owner、来源／artifact lineage、独立 outcome 的预注册比较 | 数值过而任务无益，或当前性／恢复／采用链缺失 |

小样本可识别严重退化，但 128-pair 的界不能支持很小的总体非劣边界；扩样需事前预算与同时误差分配。以上是研究约束，没有执行新的模型研究。

截至固定版本，精确算子、原生执行、时间域包围和只读消费均比早期审计更实在；belief 任务保留退化、真实结果归因和系统采用闭环仍独立开放。增加细胞数量或仿生命名不能代替剩余证据。
