# B46：从产品输入到数值模型的实际边界

## 已有固定科学原型应怎样表述

本附录继承B43完整源码链审阅，原附录Git `88000224068844965fc78577c296f2839c7e0ddd`、源清单 `959576e9d486c479541ec53e74e8f2861f6c3f2d`、读取ledger `32122d29fb9a553895cd6b97afc363dc3344e0dc`。固定Python原件包括 `neural_media_model.py` Git `281650ab9c84f747bf87d44b771c5837e12ae51b` 与 `neural_media_tree.py` Git `ae8ae423f7811f6b896e9da2039fe07a426b9b0f`。这是固定版本的代码事实，不是本批新执行。

该原型从已编码bank的四个768维F32 embedding及mask，经adapter形成16维初值。存在827123个F32参数/16个参数块。每叶已有文字、音频、图片、视频四输出；动作选择修订分配，最多两次refinement。叶联合质量以四模态质量 q_m 的 sum/8 + min/2，即半平均加半最小值评分。递归局部utility以 h(u)=9u/8+u³/64 的逆作用于均值减四分之一方差，包含公共组条件law与组质量。不能把动作概率的分类形式解释为叶只生成一种模态。

以上同时不证明基座encoder已联合训练、所有原始输入已在线消费、目标全局最优或fullθ在全部门上可采纳。旧固定catalog的上界只覆盖其声明的类；训练改变h/codec/leaf quality后须重新证明包含关系。

## B46实际产品消费者映射

| B46源码层 | 确认的实际消费 | 尚缺的数值连接 |
| --- | --- | --- |
| external_agent_migration processor / importer | 从外部会话解析、legacy rollout、metadata和可选owner observation导入ThreadStore | 没有将原始四模态数据变成bank embedding，也没有用导入历史调用NDU训练器 |
| session/turn_input.rs | realtime text / typed TurnInputRequest在start、steer和recovery之间作有owner的路由，交RegularTask | Started不是实际forward完成；无小模型h0、q/law、utility或gradient入口 |
| session/turn_context.rs / step_context.rs | models_manager的model info、provider、环境、tool/router和约束快照 | model标签/metadata不是权重加载；无827123参数格式、optimizer或FP32数值桥 |
| context_manager、rollout_reconstruction、WorldState | 整理prompt历史、工具配对、compaction与模型可见扩展context | 历史状态并未证明为未来转移/奖励的充分Markov状态，不能自动支持HJB/Hamiltonian表达 |
| SessionServices / SessionState / TurnState | 共享ModelClient、ThreadStore、MCP/exec、当前owner、等待者及动态上下文 | 接口容器存在不代表encoder、Hepta neuron/cell或NDU后端已注册为实际consumer |
| token_budget / context_window / rollout_budget | 对context window的token会计与模型提示 | 非多模态generation成本r、资源shadow price或optimal output allocation solver |
| turn_suspension / recovery | 请求身份、history boundary、epoch、failure generation与精确writer收尾 | 未保存数值训练的权重/优化器/RNG/codec/catalog/state版本，不能冒充模型训练checkpoint |
| ordinarytests | 对上述产品合同的源级回归断言 | 本批0运行；不产生训练质量、native数值相等或HIA执行证据 |

代码定位和完整blob针见SOURCE_READ_NOTES；该表逐项建立在本批50文件全文，而不是仅用关键字推测。

## 需要真正闭合的接口

首先是输入边界。应有可检查的raw modality schema、encoder版本/权重身份、mask与缺失模态规则、长度/采样率/图像视频尺度、数值dtype和输出embedding尺寸。若训练仅更新adapter，就明确基础encoder冻结；若联合训练encoder，必须把encoder参数和对应梯度路径放进实际forward/optimizer/checkpoint链。现有会话导入器的optional observation owner是数据收集责任，不自动授予训练使用资格。

其次是前向与决策边界。RegularTask/ModelClient要么明确调用数值portfolio engine，要么把engine作为有约束的工具/服务交给明确consumer。请求必须绑定初始h、生成revision budget、公共观察组、停止语义、质量/成本版本与响应中四输出身份。候选输出、已执行输出和实际质量观察分开；一次“Started”或MCP目录存在都不足以验收。

第三是训练边界。递归utility的局部梯度必须包括条件law与组质量，真实fullθ更新须与保存后的重新forward核验一致。当前hard codec cell内观测质量的导数与连续代理不同；如果以后采用anchored smooth feedback，应声明另一代理并独立验证，不能把新代理写成原hard codec精确梯度。本批没有替代ROOT正在推进的科学方法或增加菜单。

第四是恢复边界。产品的history recovery与数值训练checkpoint必须通过显式桥接记录关联，而非共用“checkpoint”名字。建议对一次实际可恢复训练单元绑定数据/encoder/weights/optimizer/utility/codec版本、精确预算、已完成步骤和原失败/UNKNOWN记录；恢复先验证状态匹配，再由原资格与资源owner接受。不可因为聊天历史可恢复就重复提交未知科学操作。

第五是HIA与Hepta cell边界。HIA能描述固定整数动作分配、资源与单位合同及后端可验证算子；语言存在不构成F32 tensor、encoder、全递归utility/adjoint已实现的证据。Rust MP1 action values与Q24 cell head也不能未经数值映射被称为Python cubic utility与827123参数模型。真正验收需同一输入和权重在两后端得到明确误差范围/精确整数一致性，并由真实consumer调用，不靠类型名称连接。

## 本批不扩大结论

当前修复建议能改善导入writer责任和路径显示正确性，不能单独提升多模态质量或证明Merton式最优控制解。连续时间推导还要求足够状态、时间尺度、跳跃/停止项和适用比较原理；有限共享参数网络通常不是可逐节点自由选动作的rectangular控制类。B46没有新数学实验、模型分数、全局最优声明或HIA运行结论。

下一批固定读取Hepta governance provider/final-use、app-server evidence与RegularTask/stream消费者，是为继续寻找明确的调用连接。所有新范围仍是未读菜单，不提前计入正式审计。
