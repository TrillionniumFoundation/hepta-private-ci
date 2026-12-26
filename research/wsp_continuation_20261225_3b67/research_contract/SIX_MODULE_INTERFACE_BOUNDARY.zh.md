# 六模块接口：有限E6控制模型与实际Laya

固定源码只读映射；未读新checkpoint，未执行模型。

| 模块 | E6/159接口 | Pocket4 Laya与尚缺桥接 |
| --- | --- | --- |
| 状态 | public43+mass33+bank9→85→48tanh→4。159域是H48、bias、显式累计fee转F64、remaining/6、rho/A、A，共53×3。 | ModernBERT/tokenizer/qtype/Transformer/LayerNorm/768维scorer及pooled ACT。无已核验的public43→token/marker单位映射。 |
| First-Passage/Reset | 31active+2refractory CTMC；前向实际消费导出tables。只改raw/generator且不重绑表不会改变前向。 | 六个允许adapter tensor内未定位独立解析reset参数；需识别实际组件、状态序、表生成器和caller。REPAIR动作、GRU reset与物理reset不能互换。 |
| Call/Put | bank是3阈值×3horizon上尾概率；SUBMIT0/1是数字终端收益的一对。 | PRICE为七个MID-return区间；ACT/ESCALATE为回答正确性类，非已证实的金融Call/Put或BUY/SELL权限。 |
| Belief | mass按完成观测和learned表更新；原head sigmoid不是privileged posterior。159只能用自己的learned-law posterior。 | option softmax及top1/margin/entropy/count进入ACT；detach取消梯度但保留前向依赖。尚缺潜在市场目标与独立真值。 |
| Continuation Q | WAIT/READ/REPAIR；STOP0；mask、first-argmax tie、fee和terminal decoder固定。zero159改变原E6 decoder，须独立保留。 | 所审head未有WAIT/READ/REPAIR Q tensor或六动作mask；broker后续控制未建立同一接口映射。 |
| NDU | 外部J=mean−CVaR95(loss)/4−calls/100及三预算。不是一般FBSDE或任意全局目标已优化。 | 已审候选pnl_reward_used=false；监督loss、有效矩阵norm、Q32权重不是在线NDU/PnL；需broker终态、单位、loader、接受/回滚与独立新cohort。 |

action4 SUBMIT0是终端提交；action0 STOP是弃权，不能合称同一“停止”。四工件策略同享public/history，隐藏law身份与独立law posterior只归评价器。

Laya来源：heptatrader@b02b5518965f613c978c117014242d95b930b4cb，research/wsp_laya_module_mapping_20261225_7b12/MODULE_MAP.json，blob127389b375e344a6201711bbed3fc5dea51e4e50；明确active_serving_identity_verified=false、cross_model_semantic_equivalence_verified=false。本报告不刷新旧checkpoint/在线观察时间。

E6来源：hepta-private-ci@67221fa3731fb8c7ab0ac6faf2f7efea988533da，research/wsp_weight_space_20261225_7b12/neuron/module_repairability_v1/SOURCE_MAP.zh.md，blob9fc1507a0dd13be074bd70367c448c04bb09fdaf。E6、HCSNQ001、HCSNPD01、Q24与Pocket4并非同一个模型的别名。

新IID元测试只评价固定有限控制工件对声明生成器的迁移；不关闭真实交易状态/标签/服务通路/收益质量缺口。
