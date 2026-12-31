# 最新六目录研究差量独立审计

## 结论与固定范围

固定仓库：TrillionniumFoundation/hepta-private-ci；主线提交 `b33629dd4317cc12ca359cb4fa611385dc905b7d`，实际 commit tree `8e4d053d74029189756fb016fe97ea411ef9835c`；比较基准 `f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc`。

这批研究增加了完整算子导数、小型连续反馈与层间训练、受限网络稳定性、跨核心重放后的有限约束无 BP 编辑，以及 HIA 仿射核和小型模型冷恢复证据。它尚未证明“直接取代 BP 获得全面训练优势”，也未证明跨任务汇集各大模型长处。

两点决定当前能力边界：

1. parameter_flow 明确使用反向伴随/BPTT；phase_network 使用前向灵敏度与梯度下降。真正不依赖 BP 的 replayed_feature_edit 解决给定有限线性约束，但原留出历史最大输出漂移仍为 0.0576241212。后加 0.001 预算守门把全部 102 个留出事件退回旧输出，证明拒绝能力，不能作为编辑泛化成功。
2. leased_stem 实际 NPZ 的 ACT 四行只读“回执、缺失、常数”三列；64 个隐藏特征和 4 个 theta 特征的 ACT 权重全部为零。任务收益来自明确编写的阈值与精确回执寄存规则，未显示连续 HCSN 动力学对这些任务的最终动作提供收益。同任务族精确状态机基线全部正确。此结论来自冻结源码及实际权重字节，不是新增消融实验。

本审计没有重新运行模型、优化器、训练或科学控制，没有修改 CI11 或源码。所有“记录通过/误差”均引用已有原件，完整性检查不冒充模型实验。

## 一、完整性及身份

GitHub compare 显示 ahead 88、behind 0，但仅返回 300 个文件，未被当作全量差量。六个指定子树分别枚举且均未截断，共 89 个文件、2,502,648 字节；基准 hcsn 树 1,763 个条目未截断，六目录在基准均不存在。

| 目录（共同前缀 tools/hcsn/） | 文件数 | 子树 Git ID |
|---|---:|---|
| phase_network_20261230 | 18 | dbcbd89686868013d1c190aca4a59af4c2c26c7c |
| phase_feedback_20261230 | 6 | b3c27a2098fc953c60cde3a8308d6935d3e6fcb4 |
| feature_gauge_20261230 | 7 | 2311464884ba50a8c0f5d75af91eb53fa51274b6 |
| parameter_flow_20261230 | 5 | 556830e0c79e1fc249a1304a6f347bf564c32b7a |
| replayed_feature_edit_20261230 | 14 | ae7c2232c55f8d6b52e8824a65bc1f9404761dcd |
| leased_stem_20261230 | 39 | c667e88c4a75664fc03eef9f16ac0aed39eab56e |

已取回并实际核对 87 个文件的 Git blob、字节数、SHA-256，只有两幅 SVG 未下载正文，也未把图作为计算证据。另有 10 个源码依赖全部匹配；结果声明的 106 项源码摘要加两个需明确路径的别名，合计 108 项全部匹配；leased stem MANIFEST 的 38 项文件全部匹配。完整枚举与指纹见 SOURCE_INVENTORY.json、VERIFIED_SOURCE_PINS.json、INTEGRITY_SUPPLEMENT.json。已审主要数学文档、核心模型、编辑/守门源码及结果，不声称对全部辅助脚本完成第二次逐行审计。

关键结果与实现的 Git blob：

| 研究线 | 核心源码 blob | 主要结果 blob |
|---|---|---|
| parameter_flow/model.py | 939701b21871b1a049943ca2de24078074bb9503 | results.json：b218a8b652443d60acbff10818fdd30663bd5944 |
| phase_feedback/model.py | 98934d49660ace3922e5421d2cb5491121403e08 | results.json：87e7785ae30cca590c469ac3a97e292cb87b029b |
| phase_network/model.py | 7870a48e1525e1d027e0a41255260d50dc369c70 | results.json：19f02c15cdb9dc40c85cd0a07d731a618355faa6 |
| feature_gauge/gauge.py | 739421c1ade3f1e4dae0b58bc689acfa241f0709 | results.json：501f3de25f7e61919cbedb19255c1bc75a6e8986 |
| replayed_feature_edit/editor.py | 4016570d9c5b9ade0551242730fa3a12fca606e6 | QUALIFICATION.json：be59b93f07075ced7f41c660ea1abf90a3d7fd5c |
| leased_stem/model.py | 8f8a92a1b9516e702660f2f103d491989348666c | JOINT_RESULTS.json：642301017eae74215196a4354fdfc46c005e21ff |

## 二、可训练导数与规范坐标

### parameter_flow

[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/parameter_flow_20261230/model.py) 保留内生边界、固定物理参考资产、状态递推和层间通路的导数。每个区间冻结金融通道，使用矩阵指数及 Frechet 导数；两层、8 步、18 参数。`ParameterFlow.loss` 构造输出伴随并按 `reversed(result["tape"])` 回传，这就是反向模式/BPTT。

[results.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/parameter_flow_20261230/results.json) 记录 12 项检查。18 参数两步长梯度差分相对误差约 2.06e-8、3.12e-9；错误冻结边界的梯度误差约 0.856，而前向值不变。12 次有界梯度步骤将同类合成教师损失从 2.6595056e-5 降至 3.2438740e-7。支持完整梯度实现可训练，不支持无 BP、跨任务语言能力或资源优势。

当前 model SHA-256 为 dad471364eb3a943b049916d43cc630b2933b9cc2f72ff62cb12c20244dd10f4。独立审查最初数值执行绑定旧 cc83b938920e386653a0fe8d34b802370b02cd3b2fd5eebecb1297077f2aca5e；final_admission_review 明确仅审当前输入准入差量，不能把旧数值运行改记为当前源码重新执行。

### feature_gauge

[gauge.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/feature_gauge_20261230/gauge.py) 的 coupon/principal/alpha/tax 联合变换保持同一合法域上的边界、equity、F/G/Call；叠加时间规范，9 参数压为 7 坐标。Debt 会变 t/R，因此不是所有金融语义等价。

[results.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/feature_gauge_20261230/results.json) 的变换误差≤8.46e-13，14 梯度差分约 5.05e-7/3.23e-8，原梯度重建约 3.96e-15；有限面板秩为 7，宽采样条件数约 12,044，窄面板约 176,203。这是明确冗余与局部数值条件的进展，未证明全域唯一可识别、任务能力或相对 BP 效率优势。

## 三、反馈振荡与可训练 Circuit

### phase_feedback

[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/phase_feedback_20261230/model.py) 研究固定金融参数、x(z)=0.30−0.08 tanh(z) 下的二状态自治系统：
z'=−z+g(q(z)−q(0))−a，a'=ε(z−λa)。
金融期限和神经时间分开，资产图始终远离停止边界。

[qualify.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/phase_feedback_20261230/qualify.py) 用 60 位向外区间三阶 jet；正态 CDF 在 |argument|<6 上采用 160 项级数及首遗漏项界。固定例 q1>0、ω²=0.09，Hopf gain≈6.097846，径向三次系数 L=(gq3+T(gq2)²/ω²)/16≈−0.120683，支持该平衡点局部超临界 Hopf。Hurwitz 线性部分加有界强迫支持有界性，不等于全局唯一吸引子。

[results.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/phase_feedback_20261230/results.json) 的三项增益记录周期约 20.9593、21.0180、21.2058，Floquet 乘子约 0.95494、0.79379、0.39910；两数值容差与稳定侧负控有保留。这些周期积分/射击不是区间 ODE 全局存在证明，也不是训练或大型模型收益。

### phase_network

[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/phase_network_20261230/model.py) 为四状态、低层单向影响高层的连续反馈网络；每次 RHS 重新计算金融特征，灵敏度由 S'=Fy S+Fp 与状态共同积分。它用前向梯度而非反向 BP，但仍是梯度法；灵敏度列随参数/输入增长，没有大规模成本优势证据。

[results.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/phase_network_20261230/results.json) 的 16 参数两步长差分误差约 5.37e-8/2.46e-8，冻结边界错误约 0.631。八步梯度下降使合成教师损失 2.3676891e-6→7.6931676e-7。切断耦合后，下层参数/初态对上层损失梯度为零，支持真实跨层因果梯度路径，不是跨任务收益。

最终作者执行为 ROG job 1a2c9da0bb1-13a23-35b；当前 model/qualify SHA-256 为 942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711 / 0503229c61dc202a2012615647bf0e97cf4bdf2d0874a12fff1fb64501de45dc。RUN_CONTEXT 保留较早缺 complex target 门的源码/运行身份。

INDEPENDENT_REVIEW 与 ORIGINAL 的非执行字段完全相同，仅 execution_id/started_at_utc/elapsed_seconds 不同；归档再执行不算第二位独立审查者。原/归档 execution 为 d5bd5048-809a-45e1-bd5e-f63c032ed564 / b77644f5-fa1e-4a02-bfd0-f02c4cfd9d21。

[周期训练文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/phase_network_20261230/PERIODIC_TRAINING_ZH.md) 固定低层周期 T≈21.20577305 与初态；上层不返回初态，故不是全网络周期。14 参数四步训练损失 1.7392031e-7→8.8024135e-8；25 次模型调用、8,020 RHS、约 22.57 秒。两方向差分不是新增完整 14 参数差分面板，也没有求周期/Poincare 图的导数。

## 四、无 BP 跨核心编辑与拒绝守门

[editor.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/replayed_feature_edit_20261230/editor.py) 为每条历史从初态重放旧/新核心，构造 A=[K';X']、B=[KWᵀ;Y]，SVD 求最小 Frobenius 更新 ΔW=A†(B−AWcᵀ)，并拒绝不一致、数值容差及预算失败。给定有限线性约束下确实不需要 BP；目标 Y、历史与新核心仍由外部给定。

[QUALIFICATION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/replayed_feature_edit_20261230/QUALIFICATION.json)：12 保护行+4 编辑行、71 特征、28 输出，rank16、条件数约 6.406。核心改 input/drive/rates，naive 保护漂移约 0.046872；修复后实际 F32 保护误差约 1.58e-8、编辑误差约 1.57e-8，更新范数约 0.10071。102 留出行不参与拟合或选择，仍有最大漂移 0.0576241212、RMS 0.0073759954；有限保护行不蕴含所有未来输入保持。

[GUARD_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/replayed_feature_edit_20261230/GUARD_ZH.md) 的 0.001 预算是在原失败后引入，不能称原始预注册。实际 paired_guard 保存两份新状态、逐事件执行两次前向，用 Fraction 比较真实二进制浮点输出差，超限回退旧输出；原候选 102/102 回退，发布漂移零是全部拒绝的结果。小 bias 候选可全接受，但同一预算也禁止有意 +0.05 编辑。需要任务条件预算和独立效用验收，不能以漂移小替代有用。

正常成本为两次前向、两份状态和比较，未展示速度优势；同一已观察历史也不覆盖策略改变造成未来输入分叉。新 ROG 恢复执行与原实验身份分开，未改写旧结果。无自动 owner 采用或生产闭环证据。

## 五、小型 leased stem、HIA 与稳定性

实际 NPZ 为 156,746 字节，blob ce231e1b0da60eb8fd04001ec872a2d6c0f704df，SHA-256 a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e；两层、宽64、输入32，37,380 F32 参数和30 F64 memory 参数。是确定性构造的小型研究 stem，不是预训练 foundation model。

[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/leased_stem_20261230/model.py)、[task.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/leased_stem_20261230/task.py) 与包一致：输入第0坐标已是类型化回执，作者明确写阈值与精确寄存规则。ACT 非零仅 (20,68)=−1、(21,68)=1、(22,69)=0.5、(23,70)=−1；隐藏与 theta 列为零。它并未从原始感知学得这些语义。

[JOINT_RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/leased_stem_20261230/JOINT_RESULTS.json) 的 baseline→threshold→register：开发60为51→60→60；原留出120为63→110→120；长间隔60为20→24→60；冲突60为26→54→60；新同族种子180为76→106→180。前四面板参与修订，仅最后为新种子；精确状态机全部正确。其他24数值输出不变并非24个真实旧任务保持。

HIA 24事件/316连续标量、9,024函数调用与 NumPy 逐位相同；核另有41,248普通调用和16非有限拒绝。其范围是仿射 b/a、theta 标量步骤；exp、投影、读出、精确规则和 SQLite 仍在宿主 Python。冷崩溃恢复、最终包冷载与 owner 控制是工程证据，不能称整个模型 HIA 原生化、更快或训练获益。just fmt 因缺 codex-rs 目录失败有保留。整个 NPZ BLOB 存储还受 SQLite 单 BLOB 上限约束，没有0.5B/1B部署或分块共享实现。

[NETWORK_STABILITY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/leased_stem_20261230/NETWORK_STABILITY_ZH.md) 的条件是同输入、有限下三角层间依赖、共同有界域、正时间下界。每层自身收缩 ρ=e^(−dt_min/2)，选几何权重使 q≤(1+ρ)/2。它不覆盖任意跨 Cell 反馈、动态路由、环境闭环或不同版本各用不同范数。theta 逐步严格收缩需正 elapsed 下界与正 rate；累计 elapsed→∞仅给渐近遗忘；exact receipt/metadata 不在收缩状态内。

实际 F64 已记录相邻不同状态都保持不变，不能把实数严格收缩套到实现。若另有统一实施扰动η可给误差邻域，但尚无认证的全局η。默认范数换算因子约102,877；实际普通范数单步增益约2.595，符合加权稳定也显示界保守。

[CORE_EDIT_BOUNDS_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b33629dd4317cc12ca359cb4fa611385dc905b7d/tools/hcsn/leased_stem_20261230/CORE_EDIT_BOUNDS_ZH.md) 使用实际存储矩阵、固定 spectrum/配置、共同域/范数，推参数扰动到状态误差；不覆盖前述 rates×1.3。改末层 out.bias 可令 carried-state 界为0而输出漂移约0.01451315，说明状态稳定不等于行为保持。实际50前向/25对控制中，micro1e-8普通范数长期界约7,964，超过状态盒；不可称紧实用界。

## 六、complex 输入准入的确切旧源码缺口

下表只定位固定 b336 的调用链，本审计没有运行 complex 探针、写测试或改源码。根代理随后报告其独立复现/修复；那是另一个执行对象，应保留原失败、源哈希与日志，不倒写本审计为执行者，也不改变此固定主线状态。

| 入口 | 固定源码位置 | 缺口 |
|---|---|---|
| ParameterFlow.forward(theta,inputs) | parameter_flow_20261230/model.py:119–122 | 第120行先 np.asarray(...,dtype=float)，后做 shape/finite；无预先 iscomplexobj。 |
| ParameterFlow.loss(theta,inputs,target) | 同文件153–158 | 先调用 forward，第156行把 target 转 float；无预先拒绝 complex target。 |
| renewal_step(channels,initial,dt,...) | 同文件63–73 | 第69行把 channels/initial 转 float 再检域；无显式 real-domain 门。 |
| ParameterFlow.__init__(dt) | 同文件107–109 | 用 isfinite、dt<=0；未显式按实数类型/complex 拒绝。 |
| FeatureFlow.forward/loss | feature_gauge_20261230/gauge.py:98–102 | chart 校验 eta 后直接传 inputs/target 给 ParameterFlow，坐标校验不覆盖这些数组。 |
| 已修复对照 | phase_network_20261230/model.py:124–128、178–182 | 转换前检查 eta/inputs/initial；loss 转换前检查 target。 |

复杂数组强制变 float 可丢弃虚部并给警告，后续 finite/shape 不再看到原类型。这里的审计证据是缺失同等门的精确源码，不能自称本次已观察新的测试失败。旧结果使用实数域，该缺口本身不推翻所记录的实数梯度比较。

## 七、原目标尚缺的证据

| 目标 | 新增可用部分 | 仍未闭合 |
|---|---|---|
| 全面替代 BP | 有限约束 SVD；规范坐标缩减 | 表示/核心无 BP 学习、宽任务泛化、同资源完整比较、真实外部目标与独立验收 |
| Neural Circuit | 连续耦合；共同范数受限稳定；HIA 狭窄核 | 任意反馈/延迟/动态拓扑、版本与权限一致、环境输入分叉、通信与全成本 |
| 在线轨迹训练 | 从初态重放新核心，不重贴旧特征 | 用户来源许可、真实标签/context、撤回、生产 owner/adoption、漂移下效用 |
| 用户增长产生新模型 | 小型合成任务和同族新种子 | 多用户净收益/干扰、负迁移、独立跨任务评估、真实预训练资源与规模效率 |
| useful work | 可计数核/有界算术及部分拒绝成本 | 独立效用、正确归因、两次前向/全部回退不能冒充模型收益 |

## 八、交付文件与未执行范围

SOURCE_INVENTORY.json 提供89项枚举；VERIFIED_SOURCE_PINS.json 提供87正文指纹；DEPENDENCY_SOURCE_EXPECTATIONS.json 和 INTEGRITY_SUPPLEMENT.json 提供10依赖、108源码摘要及38清单项；DECLARED_SOURCE_HASH_REVIEW.json 保存初始106直接映射，两别名在 supplement 解决；ARTIFACT_READONLY_STRUCTURE.json 保存真实 NPZ 计数与 ACT 非零项；AUDIT_RECEIPT.json 保存结构化结论。

本审计只用 Git/文件读取、JSON/ZIP/NPZ header及存储标量解析、摘要核对、文本/调用链审查。没有导入模型或 NumPy，没有模型前向/优化/训练，没有重提旧四 seed 或启动 CI，没有修改权限。所有新旧结果及失败按原身份保留。

