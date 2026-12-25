# MP1 联合估值接线：最小实际实现边界

基线固定 d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3。以下是拟议改动顺序，不是已经实现或已批准部署的API；本轮没有Rust候选、测试或权限变更。所有原始估值对象维持 synthetic/DENY_ALL/None 界。

## A. 先关闭输入端，不创建自报成功的 target

必须明确现存真实backend和其调用接口，而不只是新造trait名称：

1. 注册并固定真实 model/parameter/runtime/cost/completion profile；能提供当前所需latent或其不可变句柄，且解释state编码包含的预算、phase、counts、目标与版本。
2. 给出已有provider实际提交ID、状态查询、终态和产物读取接口；同一操作的unknown只允许查询原身份，不换key或重发。
3. 明确可验证的completion条件及实际成本来源：包括init、规划/估值、refinement、decoder、失败/取消已耗费用与完整wall。
4. 同一真实模型/状态/合法菜单的 joint dataset、continuation 和 Emit 值来源；经验估值保留未校准状态。若准入要求误差或根风险保证，需独立实际适用的界。
5. 给出同一owner事务如何把session predecessor、selected action、budget reservation与durable operation绑定；目前内存 Session 和持久outbox没有该事务。

缺任一项时，允许生成诊断/缺口记录，不能生成 Applied、completed_mask=15 或模型真实性凭据。字段级责任见 INTERFACE_CONTRACT_ZH.md。

## B. 原owner的最小共享逻辑增量（预计<200行，待A具备后写）

在现有 modality_portfolio 内提取统一的 eligibility/cost 查询，choose与adapter共同调用，避免在新模块复制 Adaptive/Clean/Committed 判断。固定五动作、原比较次序/1e-12规则/零占位保持；若需不同成本或部分模态，新增明确版本的profile而不是放松旧Config。

仅暴露必需的只读 snapshot/config identity/menu；公开Rust类型不赋予effect权限。初始化执行责任、requested/completed mask 与decoder reserve的语义须随新profile明确，不能把旧nonzero-hash条件暗改为实际完成证明。

## C. 完整表与跨调用预算（预计<400行，依赖A/B）

在同时依赖现有 owner 与 bellman crate 的组合层做映射，不复制联合估值公式：

- 输入绑定 reusable state ID 与具体session/version/latent/profile/模型/target；语义state编码和执行身份分开。
- 模态按名字映射；每个合法Refine必须有唯一对应模型action与所有successor continuation。
- 对合法Refine一次调用现有完整动作表；没有合法Refine时不调用禁止空表的API，只保留真实适用的Emit值。
- 完整五项owner表中，不合法项只放协议零占位；合法但缺支持、未校准为必需项缺失等直接拒绝。
- 有完整的session级结构work预留再评估，失败也保留已占/已耗记录；同一绝对deadline/cancellation贯穿所有调用。不能按成功返回的work才收费、失败无成本，也不能每轮新建WorkControl。
- MAC/wall另按真实profile记账。不能把未知的数值或population bound转换成0；经验点值许可只限明确的advisory合同。
- 所有估值与来源检查完成后才触发一次choose；table输出、state/target、menu及估值cost形成可追溯记录。
- frozen target目前没有public digest getter；若组合层需要预检身份，添加只读getter或复用真正外部冻结记录，不解析Debug文本。

## D. 复用真正生产destination（每批<500行）

实现已有 FinalUseProductionOutboxTarget，而不是另开无权限执行通道；前提是A给出的真实backend端口已存在并经过适用资格。

dispatch(request)验证独立注册destination、operation semantic/predecessor/payload、session pending动作、模型版本和预算责任，再进入现有授权后的实际effect边界。运输ack不映射成模型成功；未知结果返回Indeterminate。

observe_terminal(request)只查原provider operation，验证真实终态及输出来源。实际refinement完成后按模态确认全部latent关系；实际decoder完成且completion满足才confirm_emission。不同版本、旧receipt、预测next_state或空产物不能解锁pending。

该destination的host注册和FinalUseAuthority仍由现有host明确提供。本候选不会mint grant、adopt operation、启用默认权限，也不会把DENY_ALL估值强制转换为授权对象。

## E. 原profile与真实profile的边界

| 项目 | 原MP1可保留 | 真实profile必须补足 |
|---|---|---|
| 法定菜单 | 原5项与policy/预算谓词 | 实际模型支持/完成/输入约束 |
| 成本 | 351232/3584/330240/8704 的独立研究值 | 模型实际cost、估值与传输、失败/取消记账 |
| STOP | Emit预付decoder，等待确认 | 完整真实输出与completion验证 |
| 完成 | 4非零摘要关系 | 真实输出形状/codec/类型/来源与requested mask |
| 估值 | 固定eta经验count/N点值 | 真数据映射、适用continuation、必要误差/风险界 |
| 派发 | pending禁止第二次choose | 持久事务/独立观察/unknown不重发 |

## F. 根统一测试的最小实际验收目标（未执行、未固定新样本预算）

接口连通后先对同一真实轨迹做源身份和账本对照，不改既有科学目标来挑好看子集。检查合法动作缺支持、非法非零占位、模态交换、错误/旧版本receipt、缺输出、重复调用、choose后失败、unknown/restart、共享deadline及跨调用work超限。它们是工程失败分支，不冒充模型质量数据。

模型验收须另有实际backend至少一条完整输出轨迹、所有实际选中refiner/decoder receipt、总费用与budget一致；四模态要求四路真实输出。校准/风险/策略收益和端到端性能必须保留独立评价与所有负结果，不能由上述fixture推出。

在A输入和现有授权接口被明确之前，编写完整“成功adapter”只能自报这些缺失条件；本轮据此选择交付精确阻塞清单。
