# B60 与 encoder → forward → 递归 NDU → 联合输出控制的实际接线

## 已知研究能力与本批可证范围

用户目标是在 Hepta neuron/cell 框架下，把原始文字、声音、图片、视频变成受控 forward 过程的初值，通过动态递归 NDU 与类似 Merton 的资源/输出组合选择共同训练和推理。本批审阅的是固定 9b849 的会话历史、媒体协议、配置与事件边界，未运行研究模型，也没有新增优化结果。

此前 ROOT 已核的研究原型每个叶子已经持有四种输出，用联合 mean/min 质量评分，并最多进行两次修订；不能再把它描述成只挑一种输出标签。原始 bank 中已预编码的 embedding 被适配到初始 memory，也不能被写成基础 encoder 已完成端到端联合训练。本批协议源码没有改变这些既有研究事实。

本批能够明确定位的差异如下：

| 环节 | 本批实际生产/协议结构 | 还需建立的数值合同 |
| --- | --- | --- |
| 原始输入 | v2/turn.rs 的 UserInput 和 into_core 传递文字、图像/音频 URL 或本地路径及其它输入类型 | 原始样本规范化、基础 encoder 的真实调用与其参数/预处理版本 |
| 初始状态 | history 的 InitialHistory、ThreadData 和配置恢复会话历史/metadata | 数值 memory/state、shape/dtype、初值与 encoder/checkpoint 绑定 |
| forward | core item 转换和事件映射承接 provider/tool 输出、图像/音频等内容 | 与具体 θ 同身份的真实多输出 forward、状态转移、质量与资源观测 |
| 动态选择 | ThreadGoal、token/时间 usage、工具状态及配置能力 | 明确动作集、预算单位、条件 law、STOP/跳跃成本和递归 NDU profile |
| 联合输出 | 协议有多个媒体内容结构；既有研究每叶有四输出 | 产品层一次 portfolio 输出的共同身份、跨模态一致性、同一资源/效用评价 |
| 训练和恢复 | reload_user_config、thread resume、rollout sidecar | 数值参数更新、优化器状态、checkpoint 冷加载及 forward 复验 |
| Hepta/HIA | 命名模块、Hepta 证据协议和既有运行时合同各自存在 | 精确后端算子、dtype、梯度、成本和生命周期映射；接口名不能替代兼容验证 |

这是对本批具体调用边界的审阅，不是宣称全仓不存在任何 encoder、训练或媒体实现。已读范围之外的调用者仍须按固定源完整追踪。

## 1. 输入边界：媒体引用不能直接作为已训练初值

实际源 codex-rs/app-server-protocol/src/protocol/v2/turn.rs（blob 75bdcb47e305b1b0fb1f192d537bed94042b9564）311–391 行把 UserInput 转到 CoreUserInput。它做数据结构转换，未在该函数执行 tensor encoder。TextElement 标注字节范围，而 text_char_count 使用 Unicode 标量计数，两者不可混用为数值输入维度。

此 enum 没有独立 Video 变体只约束这一个入口；不能据此否定其它 realtime、structured tool 或研究数据路径。要接原始视频，应选择已有实际消费入口并固定帧/时间采样与音轨预处理身份，不能用“JSON 可以放任意值”当完成接线。

最小实现接口应在真实消费者处返回明确的 EncodedInitialState：样本与预处理身份、encoder 参数身份、有效模态 mask、状态维度/dtype、初始 memory 和必要预算。若该状态不足以确定未来转移与奖励，必须增加 history 或 belief；encoder 存在本身不能推出 Markov/HJB 前提。此接口名称仅是设计说明，仓库本批没有新增同名类型。

## 2. forward 与联合输出：保留已经存在的四输出

v2/item.rs（blob 6881d12099d8cd6228530170100184a757825eb5）810–990 行转换 CoreTurnItem；1578–1618 行定义动态工具文字、图像、音频内容。event_mapping.rs（blob b32b15272ba4791db5a253ecc50555bf29b4ef14）25–29 行明确状态检查和副作用留给调用者。这是请求/响应产品表层，不能仅凭 item.completed 判定数值 rollout、子进程或 agent 全部完成。

要复用研究原型，需把一次完整 forward 的结果绑定为同一版本的 ForwardOutcome：共同 θ 身份、四输出内容与硬 codec 结果、质量向量、下一状态、真实机会分支/行动概率以及资源增量。不能把先前 fixed-law upper 的范围自动扩到可改变 encoder/decoder 的 fullθ 网络；也不能用 UI 的完成通知替代数值产物校验。

四输出已存在的研究链可作为后端起点，剩余差异集中在真实原始输入、预算、显式风险/相关性与跨模态语义一致性，以及产品 Hepta cell 消费，而不应重新开发一个仅输出模态标签的替代目标。

## 3. 动态 NDU 控制必须有自己的状态和成本

v2/thread.rs（blob 61ea73a23c2f3ccbdde2dabb31e088eadea9eb76）781–829 行的 Goal 以文字、状态、token 和时间记账服务当前产品任务。v2/thread_usage.rs（blob 249cfa969b2d74e2ef92b99af907e82bddb5230c）给出估计 credit/USD/token 分类。它们都没有在本批定义多输出 portfolio 的数值财富/资源状态、条件 law 或 recursive utility。

最小剩余代码连接应是：从真实 forward/codec 收集状态和代价，构造版本化 PortfolioState，调用具有明确 profile 的 NDU 后端，再把选择作用到已授权的下一次 forward/refine/STOP。阶段成本与 terminal score 的扣减位置要明确，避免双扣。token/reset/工具动作属于有限跳跃时，不应直接宣称 Brownian 模型或套用扩散协方差。

模型需要的共享参数约束、质量门及动态预算，应在该数值合同里显式表达。只在每个节点独立贪心选动作无法自动满足共享网络参数可表示性；普通会话 Goal 的“Active”也不是数值可行点 θF。

## 4. 冷恢复必须恢复 θ，而非只恢复对话

history/lib.rs（blob f519f52822b5aeb371111959b86fcc89d9c02cca）与 rollout_payload.rs（blob 3831d86072083f0f02fafbf3d3ff7262db7262f7）保全会话和 sidecar；v2/thread_data.rs（blob d538c8b7e13ae25e926bd81826459d6cbe8a4311）区分局部/未加载历史。v2/config.rs 1057–1061 行的 reload_user_config 还明确不刷新若干会话静态默认值。

接入数值训练需另外保存并检查：原始数据/预处理版本、所有参数块的 layout/dtype、encoder/decoder 与 cell 身份、优化器/步骤、NDU/profile/cost 版本，以及必要的 RNG/抽样状态。产品只应在准确恢复后调用真实 forward 复验；不能把创建 run-start metadata、恢复文字历史或读取旧 checkpoint 写成新训练完成。

普通最小回归应采用固定小样本，检查同 θ 冷加载后的输出/状态/质量合同；没有实际执行前只记回归方案，不产生“训练完成”证据。

## 5. HIA 与后端支持应逐算子对齐

本批没有执行 HIA。其可用性必须沿既有已装后端的实际算子、类型、资源和 receipt 合同确认。整数动作分配、F32/F64 张量 forward、梯度、连续 utility 求逆、跳跃成本和冷恢复是不同能力，某一小整数 native 成功不证明全部模型可运行。

合理的最小桥接工作是为实际已用的每一算子提供 dtype/范围/舍入/梯度/预算合同，并在 Python 研究侧与目标后端之间做同输入正常一致性回归。先保留真实未决 HIA/云作业身份和 UNKNOWN，再由 ROOT 依原恢复流程处理。不能借普通 process 协议或新启动绕开原状态不明、限额、权限或 owner 边界。

## 6. 本批后续优先级

首先修 F60-01 的内容预算正确性；它是独立普通产品问题，不代表递归 NDU 理论或训练 blocker 全部闭合。下一批固定 scope 的 actual thread_processor、输入/恢复正常 fixture、context 构造和 Hepta UI 消费者，将把本批 wire 类型追到执行位置。

数值主线仍应独立保留真实原始输入 encoder、joint forward、可行性恢复、global NDU、参数更新/冷加载、资源约束、后端兼容的分别证据。B60 没有新增 θF、全局最优性、模型质量、测试运行或云资源可用性结论。
