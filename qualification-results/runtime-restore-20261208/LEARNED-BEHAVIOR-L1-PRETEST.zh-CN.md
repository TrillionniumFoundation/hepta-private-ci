# L1：固定整数行为规则，PRETEST

本阶段实现纯描述模块 `research_readout_behavior.rs`，注册到已有 cold 模块；没有 ModelUse、随机发生器、Generator、FinalUse 或命令入口。完整 input/score/binding 报告保留原字节 SHA，且数值报告使用 mixed-type JSON 编码。原 ranking 提案的编码修复另立 `6dee51232`。

结果前已选定 `b=2^30`。若真实后续生产者提供均匀 `U∈{0,…,2^32−1}`，left 区间 `[0,m_left)` 恰有 `m_left` 个整数，故其概率精确为 `m_left/2^32`；right 为补集，abstain 为空集。两个排序方向分别给出 `.75/.25/0` 与 `.25/.75/0`。正支持目标的最大重要性权重为 4；abstain 的正目标质量仍不支持。相同分数使用完整原公开 view SHA、再 candidate ID。程序分数不被当作 calibrated risk。

新增三个待执行 unit tests：两排序方向的四个区间边界与原质量；公开 tie／完整程序顺序／NaN／伪 qualified risk；完整公开输入或 source-session 改变的绑定。测试输入都是明确人工分数和给定随机字节，不声称运行模型、抽随机或获得任何标签。

本阶段仅 `git diff --check`；未编译、未测试、未 format，等待父线冻结新源码 gate。实际 forward=0、program=0、fit=0、随机 draw=0、科学 N=0。L2 必须从真正 owner/session 产生独立决策 ModelUse，不能把本模块的描述性 constructor 当权威。
