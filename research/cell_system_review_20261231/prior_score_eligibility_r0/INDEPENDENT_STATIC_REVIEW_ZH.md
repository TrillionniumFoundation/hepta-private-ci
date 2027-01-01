# Prior-score eligibility R0 独立静态审阅

## 结论与范围

对已冻结的两个 Python 源文件、协议、10130 字节理论稿及原结果的身份、计数和指定反例，未发现阻断所述有限参考结论的问题。本次只读源码和保存结果，没有导入候选、重跑资格、生成观察、训练、调用 HIA 或取得 owner 权限。

原执行记录为 exit 0、外层 0.7775411829970835 秒；本审阅不把该耗时改称独立审阅运行耗时。原 63 条历史、126 个下一观察、504 个坐标导数对照和 10 项汇总检查保持原口径。504 是对照数；源码每个坐标分别计算旧、新历史的 tangent evidence，并不是总计只有 504 次函数调用。

## 已读身份

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| analytic_prior_score.py | 4515 | 5484dfaf38f02fbe8b71e1c98d9fa3b4211ce3d1d7434f9eca10669e9f498c3d |
| verify_prior_score.py | 9284 | c4ef534968317238f12b2658c92d88652b55fb863774ea7a1f9d8683026e6563 |
| PROTOCOL_R0.json | 1742 | 8d8439d8287e6b65bae54620c6b33616d9ec8185fa73ed3e81a6d9309fa902da |
| RESULT_R0.json | 334422 | bf45bf8bbde8f9d82e46bca9edb433ceeefde9814b8fdb7335ccaddbba62363d |
| THEORY_AND_HIA_ELIGIBILITY_ZH.md | 10130 | 44db03cc95b2261b694b5d6146034bf75e8cb1d6ad6a95ad5193580353343aaf |

固定 prior-edit 依赖为 9b98d3b01f2267bd1e3d082f093e7c8dba31d3aa662ffdf861828c16aec02a9a。该依赖已在前一项独立审阅中读过；本次没有修改依赖。原 EXECUTION_R0.json 为 dfd8f91666c89dcba494c35dea8bcb20d46e0f5fd0ac7a84f4718d529caa73cb，记载源与依赖未改变。

## 数学和实际代码对应

固定动力学、同一正 softmax prior 及真实相邻历史下，log evidence 对 prior logit 的导数为参数 posterior 减 prior。相减旧、新历史后得到下一观察 NLL 的梯度 g = m_before − m_after。源码 tangent 独立传播未归一化质量和导数，不调用 posterior score 或 migration；其 softmax 初始导数和第一观察不作 hazard transition 的索引正确。

反馈前双分支函数只读取原 joint，分别计算两种可能观察的概率及更新后参数边际，不消费 cursor。原结果把这两分支与真实 advance 产生的对应差值比较。各坐标的模型条件均值为零，成立的分布是当前模型自身的 predictive law；失配环境下不能据此宣称均值为零或已校准。

精确零和、L∞ 不超过 1、L1 不超过 2 均由两个概率向量之差得到。逐坐标 ties-to-even 量化的半 LSB 界、四维整数和绝对值不超过 2 及 L1 上界在源码中分别核对。保存反例的量化和为 −1，与“原面板最大绝对残差 1”一致；实测 1 不替代理论上界 2。

把同一历史的参数 posterior 作为新 prior 并保留该历史，得到参数似然平方后的边际。源码使用原 prior-only migration，cursor 不变，旧 state 未修改；这不等于隐状态连续演化下再 append 一遍历史。原证据增长 420523/16564224 等于 likelihood variance 除以原证据，不能被单独解释为独立任务收益。

## 权限与适用边界

negative_log_score 的模型和 cursor 检查是结构检查，不能认证两个 state 确实由同一原 owner、同一观察产生。源码文档和理论明确保留这项前提，未把公开结构当作事实来源。延迟反馈必须绑定原 action-time state、原模型和观察身份；本参考没有实现一次消费、撤回、采用或冷恢复。

原执行只覆盖固定四原子、所有长度 0 至 5 的短历史。独立 tangent 的更宽输入接口不构成其所有输入已资格的主张。理论中的三维特征族属于未执行扩展；对固定有限节点，梯度等于前后特征期望差，但指数倾斜的连续密度一般不再是多项式，原均匀先验的 Gaussian 积分精确性不能自动继承。

本审阅没有重新核查所有 Rust 接线，也不把理论稿列出的原生接口差距当成已经由本参考关闭。保留原源、结果与执行记录不变。
