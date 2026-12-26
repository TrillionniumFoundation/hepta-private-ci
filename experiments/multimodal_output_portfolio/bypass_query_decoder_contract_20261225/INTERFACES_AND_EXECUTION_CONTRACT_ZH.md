# 最小实现接口与执行前冻结合同

这是非可调用接口计划，不是已实现/已资格训练器。当前不得导入模型、读取旧fit/selection/evaluation/confirmation、训练或执行新的gate界。本目录不改变原Optional源和价格。

## 1. 参数所有权：先采用固定parent的独占query head

最小切片保留原baseline全部847参数、mean、prior、channel和价格原字；新建query专用W_Q∈R^(8×42)、b_Q∈R^42，共378个可训练存储坐标。初始可复制旧head作为明确的同anchor对照，但原head_w/head_b仍不可变。初始query parity需未来新资格验证，不因“复制”就宣布已通过。

生成保持真实full400 parent16和两个事件后的child16；仅其末端query head改用新θ。B仍使用原head。先不训练encoder、adapter、body、driver、belief_driver或channel，因此已保存真实child特征对本θ固定。允许cache的前提正是此参数隔离；训练范围扩展必须另立profile和失效规则。

参数盒必须在新代码冻结前选定，并至少满足原terminal/logit的准入界。拒绝非有限、形状、profile、参考身份和所有权错误须在新物理调用前发生。现理论未选择学习率、步数、seed或额外数据。

## 2. 对象与函数合同

以下为语言无关接口，字段不是生产权限令牌。

|对象/入口|必需绑定|允许读取/返回|
|---|---|---|
|FrozenBaseline|原参数字、source/profile、mean/prior、price/cap、评分law版本、输入规范|只读；修改时拒绝，不以新baseline替代|
|QueryParameters|独立head字、形状/盒、parent/feature版本|只有378坐标可更新|
|prepare_parent|FrozenBaseline、observed、request id、显式ledger|一次encoder/initial/parent16，返回不可变full400状态及trace身份|
|generate_counterfactual|同一parent、query参数、固定channel、训练模式ledger|停止输出、两事件/后验、query child输出；不接收realized Y或ScoreSupport|
|score_counterfactual|完整生成图、授权ScoreSupport、费用合同|m_B、m_Q、query NDU、完整target/event/token联合原子、已付work|
|query_risk_pullback|同一次图/评分所有者、risk目标|完整∇θ logM_Q或∇θM_Q；明确正负号、不可混用|
|query_ndu_pullback|同一次图/评分所有者、原H tape|完整∇θV_Q及root聚合；与外部risk分开|
|training_state|原anchor身份、θ、Adam等完整状态、global step、全proposal ledger|在固定合法边界续接；拒绝新baseline或丢掉已拒提案成本|
|DeploymentPolicy|显式tag、weights、source、law、费用、校准selection seal|tag只能是BareBaseline、PaidGate20_37，或另经资格的NewLottery19_37|
|deploy|已封存tag、observed、合法随机字/环境channel、预算|只运行选中路径；返回实际payload、完整状态/费用/attempted及completed计数|

score返回不得作为当次生成控制输入。训练可以用离线监督梯度改变θ；那与直接把Y传给推理gate不是一回事。query必须在门允许后才取得真实E；模拟枚举E仅限离线已声明环境合同。

BareBaseline标签只携带原anchor及其输入合同，不携带或读取新query参数；直接进入原static19，不先调用gate或新query head。非法query候选独立拒绝，不能使合法B标签失效；不允许先把NaN query算出再乘0冒充bypass。PaidGate20_37保留原收费，不因g=0免掉已经执行的gate。NewLottery19_37未实现；必须证明选择装置抽象价如何计入、实际操作是什么、是否与未来Y/E/O独立，不能只换tag名字。

## 3. 梯度接口的必要区别

外部risk若返回正CE梯度v=∇CE_Q，则∇M_Q=−ηM_Q v；若返回loss=logM_Q/η，则∇M_Q=ηM_Q∇loss。调用方必须按字段声明处理，不能把正utility VJP当loss梯度。

counterfactual训练不乘部署gate的g。混合部署目标的query梯度必须乘相应完整action credit，g=0时为0；两者都正确但代表不同目标。借由counterfactual训练绕过信用消失不能被报告成“实际混合目标在g=0有非零梯度”。

在本head-only合同下，真实state前向仍是400维，参数VJP可直接从固定state特征到head；不需要为未训练parent参数伪造新reverse工作。若输出input VJP或扩展训练parent，必须把完整parent/initial/held-input/channel/Bayes/implicit路径恢复且只连接一次。baseline权重冻结不令baseline input VJP为0。

新query输出若改变token概率，完整categorical score仍须进入外部矩。若使用实际codec，soft与actual两张图、量化/离散边界和候选实际payload评估必须分开，不能声称一次连续VJP覆盖所有codec字节。

## 4. 固定branchwise训练与候选选择

未来可执行协议须在第一次模型调用前补齐并冻结下列字段；当前未填这些执行参数，因而不宣称可直接运行：

- 原anchor/source/law/价格/hash、允许可见信息、输出评分合同、hard cap。
- 已授权训练/校准/evaluation清单、用途、访问顺序；旧confirmation保持不读。复用development必须如实标记。
- query参数盒、初始化、优化器、全部状态格式、每阶段最大更新数、回溯/候选数、停止/拒绝及失败规则。
- Phase I pooled query risk目标、相对固定baseline门、δ及认证裕量；不自动降低门。
- Phase II原NDU目标、独立外部约束、固定候选菜单及tie，校准一次后selection seal。
- 生成完整反事实branch还是采样；若采样，重要性/score处理与方差控制固定，不把采样值当精确全law。
- 全部forward/reverse/scoring/cache/transfer操作的预计上限、真实计数位置、原件限额和实际监督器期限；首次失败无自动改门或换seed。
- 暂停/续跑时完整θ、optimizer moments/global step、ledger、已完成评分和参数身份；只重算未完成且被明确授权的片段。
- 当前实验仅承担有限实现/开发评价，不承诺真实人口或自然四模态收益。

菜单必须包含原BareBaseline。全部query提案和paid-gate候选保留，不只保存calibration winner；选择完成后evaluation只报告，不再重选。无法认证非baseline候选时返回B，并保存“无非baseline证据”的结果。

## 5. 费用与原件的检查点

counterfactual full graph可以复用同一prefix，但原图实际57/context的调用必须核对：prefix17、gate1、query1、child32、head6。query-only训练若省掉不需要的操作，是另一个明确离线执行布局，须保存实际调用数；不能照抄57虚报或把省下的offline操作重写成旧部署收费下降。

若固定head-only缓存：首次child特征、K/后验、baseline输出及law生成均付账；每次新head forward、完整目标/梯度、校准及失败全部另记。feature owner和所有冻结参数的hash共同决定cache键。统计“命中”不是再做物理forward，也不是首次特征免费。

每个实际返回先保全原数组/形状/dtype、请求/参数/图身份，再做有限性、门和语义断言。无法保全必须标“计算已完成而原件不完整”，保留已完成prefix，不能伪造全部成功。baseline拒绝/训练失败后需证明原anchor全参数原字不变。

部署只执行一次所选carry路径与最终head，不在用户请求内暗中枚举两个child再声称在线37。实际predicate、gate、K、head、encoder和tick的attempted/completed分开；状态回滚不能退还已发生计算。

## 6. 首次实现资格应覆盖的有限见证

这里只指定必要逻辑覆盖，不运行、也不把未确定的调用数当已冻结执行计划：

1. 同anchor无更新的BareBaseline逐状态/输出/费用一致，gate/K/child/H调用为0，baseline参数不变。
2. 查询head初始化同旧head的正确接线；新θ只改变query输出，baseline及parent字不变。
3. g=0的部署目标query梯度确为0；同一个θ的counterfactual完整风险梯度可非0，并用独立方向差分核对两者各自目标。
4. 全categorical score与连续reward路径；固定遗漏负对照必须相对同方向FD偏差检验，不能只要求好坏梯度不同。
5. 被付费观察的event/target/token完整law、费用、后验一致；目标扰动不改变生成树。
6. 真实paid gate20/37与BareBaseline19分别计费；不可接受“算gate后把账本改19”。
7. moving/shared baseline被不支持的profile拒绝；对故意修改anchor及cache依赖的输入在物理前拒绝。
8. pooled CE与mean conditional CE反例、可见gate的风险相关性反例、δ>0无可行锚反例。
9. complete ledger、拒绝后不变、失败原件前缀、续接owner/参数/优化器身份及预算门。

以上必须在新source+实际executor完整发布后才可执行。旧Optional29图、原37图、gate界、既有训练与确认集均不重跑。这里完成的是方法合同，不是该新实现的测试结果。
