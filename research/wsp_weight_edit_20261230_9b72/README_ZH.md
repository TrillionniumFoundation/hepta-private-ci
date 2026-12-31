# Hepta WSP：真实权重编辑与原生 HIA，2026-12-30

本增量接续 `wsp_checkpoint_bridge_20261229_c072`。Stage C 将 speech TRAIN 一维解析解实际写入四个 CURRENT checkpoint，与同族 PG512、未编辑和零输出进行完整 Predictor 对照。12 次编辑及恢复通过，66 个原输入身份前后相同。

- [Stage C 方法、实测表和执行范围](speech_stage_c/README_ZH.md)
- [Stage C 完整原结果](speech_stage_c/RESULT.original.json)
- [独立精确区间审查](speech_stage_c/RESULT_REVIEW.public.json)
- [此前 Stage B 的求解定理](prior_stage_b/SOLVER_THEOREMS_ZH.md)
- [Stage B 完整原结果与Library保留位置](prior_stage_b/ORIGINAL_RESULT_LOCATION_ZH.md)
- [原生 HIA 缩放核与实际 ABI 证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/80909731a26c873fa1901f46b049a2687466c43e/research/wsp_hia_f64_scale_20261230_9b72)

Stage B 是此前已完成的实验。原结果解压为 2,027,556 字节，SHA256 `25bbdd27de41beb132ce30649b8781344989e53a499634dbc5535893dd9b0424`。旧文件中的未测状态按当时原文保留；Stage C 提供后续独立执行证据。

直接编辑与 PG512 的目标值几乎相同，本例 PG512 用时更少。零输出解释超过 99% 的改善，支持解码器尺度修复，尚不足以证明新增内容能力。

公开源码、方法、数值结果和输入摘要。原 checkpoint、训练样本、激活及候选权重保留在授权私有环境。公开协议投影明确标注路径删减，不作为原始执行字节。后续数据验证与原生工件桥按实际完成结果追加。

## 后续已完成增量

- [Pocket4 实际模型、训练和输入链路审计](checkpoint/README_ZH.md)：当前是 Laya + RowLoRA，114 completed、0 running，最新候选没有 forward trial。
- [解析事件核与全局 NDU 的精确行编辑](event_kernel_editor/DERIVATION_ZH.md)：128 个合成精确对照、两个独立闭式例；真实权重到事件核的绑定仍待实现。
- 原生 HIA 已生成12份完整候选权重文件，3,194,880次缩放与Stage C工件逐字节相同，原检查点保持不变。

这份事件核参考是数学与实现验证，未产生新的神经模型性能结果。第三组语音数据的项目级暴露审计已发现整个FSDD池被早期研究读取，因此后续组不能称为全项目独立新测试。


## Stage D：已完成三组输入验证

[实际原生候选完整回放](speech_stage_d/README_ZH.md)已经完成4个CURRENT、672次完整Predictor前向、12次编辑与恢复；原文件和张量全部保持不变。直接编辑与PG512在12个checkpoint×split组合全部严格劣于零输出，zero解释100.012926995%–100.321477531%的直接法改善。停止调这个一维族，转向输入表示和目标可恢复性。

[12行质量表](speech_stage_d/D_QUALITY_12_ROWS.csv)与[48个精确经验NDU区间复核](speech_stage_d/INDEPENDENT_REVIEW.public.json)公开保留全部负结果。第三组仍准确标注为当前lineage未见、项目既往已暴露，不称独立盲测。本文中的Stage C训练内结果和Stage D跨组验证按各自实际证据解释。


## 新增：公开方法重放与真实表示诊断

- [公开WSP实际复现](literature/RESULTS_ZH.md)：114项上base 3、ICL 110、作者固定补丁103；严格评分2、110、100。三组同支持/同范数随机方向均未改善，四次张量恢复和最终114条原始生成恢复通过。224次forward、0backward、0editor API；未复现自主编辑器搜索。
- [真实五组表示消融](speech_representation/ACTUAL_ABLATION_RESULTS_ZH.md)：32次缓存tanh批处理、0新Predictor/梯度。四组hidden均有64个不同样本、中心化数值秩63；输出与目标cosine仅约.0188/.0107。输入零空间接口512个父基线配对均改善，但source=target，identity本就零损失，属于输入回用诊断。
- [NDU评价器与可解规划条件](ndu_binding/NDU_EVALUATOR_BINDING_ZH.md)：绑定外部真实回报；给出加权L2误差界及精确仿射真实回报族闭式最优条件。完整非线性checkpoint效果另由实际回放决定。
- [实际对照图](figures/Hepta_WSP_Actual_Controls_20261230_9b72.png)：全部已测条件和zero基线均保留。

原生运行时新增[任意有限FP64稀疏替换及60-call实际批量桥](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e071576b70eac253bacc2b8c4d283436280de12e/research/wsp_hia_f64_scale_20261230_9b72)。本研究路径不修改生产CURRENT。下一种masked ridge候选须另冻结完整求解/梯度/回放协议，未执行结果不计入上述完成项。

[公开范围与CI状态](PUBLICATION_SCOPE.v4_ZH.md)保留数据暴露、历史失败和未闭合管理状态。


## 完整输出头编辑与五组实际回放

[G完整结果](head_refit/G_RESULTS_ZH.md)保留4臂×5组×7方法全部140组。
direct在20/20组合好于unchanged，但18/20组合差于zero及constant，其中16/16非TRAIN组合全部失败。
external四臂共256条配对均差于zero和constant。没有据此调参、扩训练或修改门槛。

解析masked ridge与GD512平均MSE的最大差为1.734723475976807e-18。
18/20组的全部64个Y逐字相同，合计1277/1280个Y相同；中间MSE字并非全部相同。
两者基本解决了同一固定头部子问题，但没有修复可泛化内容。

实际2080个Predictor batch含960个恢复验证，24次候选编辑和完整恢复全部完成。
四臂六γ搜索与准备CPU合计0.869046061秒，GD额外9.972700513秒；后者共享选定γ，不能称等总预算完整BP比较。
实际原件、冻结资格/规则、失败历史、费用和独审范围由包内清单绑定。

[新图](figures/Hepta_WSP_Head_Refit_20261230_9b72.png)展示全部20组合与CPU成本。
[数学界](head_refit/SURROGATE_TO_TERMINAL_BOUND_ZH.md)明确精确损失、浮点聚合和终值舍入误差，
TRAIN/置换设计的界不得跨对象套用。

[Pocket4 13:04纽约时间复查](checkpoint_refresh/README_ZH.md)仍是114完成/2失败/0运行、未有forward试验。
它实际重读候选manifest与少量状态；未再读基座/adapter/OMS。
[main增量核对](literature/LATEST_SOURCE_DELTA_ZH.md)固定到db55ef2e，重点四源码未变。

真实Y向量与原始执行凭据保留在用户授权的私有证据中。公开结果明确命名为投影，保留全组指标、
逐样本MSE、比较、身份和原件摘要；公共投影不能自行复算隐藏Y上的F。
独立审计确实是在完整原件上执行，不能把投影SHA写成原件SHA。

HIA最新实际终值桥在hepta-runtime PR #763：120次完整矩阵只读调用，0新模型调用、0采用。
相对原模型NDU提高不等于超过zero/constant或已修复端到端收益。
本次范围见[第五次发布说明](PUBLICATION_SCOPE.v5_ZH.md)。
