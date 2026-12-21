# B51：真实产品上下文消费与数值NDU的接口边界

## 已有能力与当前新增证据

本批只读固定9b849的客户端、多代理、extension工具和world-state消费者。50件17535行完整源码与16个跨批上下文片段表明：客户端确实经MessageProcessor接入会话；多代理处理器确实调用AgentControl；extension ToolAdapter确实传递模型名、history和环境上下文；每个采样步骤确实捕获/保存WorldState并准备模型输入。这些是运行时代码接线，不是目录名推测。执行次数仍为零。

数值研究事实沿已封B43主目标附录88000224068844965fc78577c296f2839c7e0ddd及B50边界bf48e38f66cb0c24818de17664c8a32f13456a39。研究小模型使用bank预编码embedding+mask形成初值；四模态完整输出已经存在于每个物理叶；联合评分为sum(q)/8+min(q)/2，并允许最多两次refine。827123参数、forward/adjoint/codec实验的真实验收由ROOT独立维护，本批没有新分数、新θF或新训练声明。

## 精确对应与缺口

| 目标环节 | 本批实际消费者 | 能确认的边界 |
|---|---|---|
| 原始多模态输入与encoder初值 | test_codex的真实ThreadManager/extension fixture、客户端typed request | 输入/配置/测试fixture存在；这里没有基础encoder的数值联合训练入口 |
| 多输出forward process | 真实model/tool请求与extension结果通道 | model名/工具结果不等于四输出Python树的同一forward；既有四输出事实另由B43数值源支持 |
| 递归全局NDU | world-state和工具schema可传文本 | 本批未实现utility law、风险、停止成本或adjoint算子；“world state”是模型上下文快照，不是已证Markov充分状态 |
| 数值weights/checkpoint | agent冷加载会话config/role/path、历史持久化 | 会话恢复不是θ权重冷加载；需要显式模型artifact/shape/dtype/版本/同一forward验收合同 |
| Hepta neuron/cell执行 | 既有核心会话/Hepta准入由先前批次审过 | B51没有证明研究NDU调用已通过真实cell；接口类型存在不足以证明消费 |
| HIA后端 | 本批没有HIA执行 | 不新增浮点/梯度/跳跃成本支持声明，也不把普通整数动作分配能力当完整模型可用 |
| 资源组合与动态预算 | token/window预算、客户端channel/event队列 | token预算不是CPU/GPU、内存、codec时延或科学资源组合；F51-01/02恰是边界未完整覆盖的实例 |
| 模型可见状态一致性 | 每步AgentControl清单→environment snapshot→history→采样 | F51-03确认清单单独变化的显示遗漏；修复它只闭合状态表达一致性，不证明NDU最优 |

## 对后继实现的约束

若将研究方法接到产品，adapter必须让相同输入身份、encoder初值、四输出law、成本/停止语义、数值参数与真实forward共享可验合同。若encoder状态不足以决定未来转移和奖励，需保留history或belief；不能仅因存在encoder或WorldState类就采用Markov/HJB结论。

当前四输出joint mean/min是实际已有结构；预算、跨模态语义一致性和显式风险/协方差目标仍需分别定义。不能把某个小固定catalog/class的旧upper当全参数类或生产模型保证，也不能把局部功能修复转述成所有blocker已经闭合。

下一批将读HNMF/Bellman reference与source registry。即使其数值定义和研究相似，也必须找到真正导入、调用、artifact加载和结果消费者，才能升级为产品接线；draft和qualification功能可作为参考，但不能以通过其局部fixture替代完整模型验收。
