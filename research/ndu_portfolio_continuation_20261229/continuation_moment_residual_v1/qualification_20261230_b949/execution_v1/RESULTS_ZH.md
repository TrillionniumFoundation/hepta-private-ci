# MomentBox 固定资格的实际执行结果

**32/32 记录、405/405 检查通过。** 预运行源码于 Git `7afae01ca058e603fe6b67c626eb7f1562a25d71` 冻结，8 个新增文件逐字节读回一致后才启动本轮；原核心十个文件与 `9665106b544c28e3c32345b34993aaf3250e19b0` 的 Git blobs 完全一致。SOURCE_MANIFEST 的 SHA256 为 `2c3e4b546a56bbc55e502bf4d65c2c7325d3905ab9e7e59c3e833c4e60969b7a`。

## 实际工作与监督

| 项目 | 实测结果 |
|---|---:|
| 正/拒绝记录 | 16 + 16 |
| 公开 API 调用 | 41 |
| 元数据绑定/完整 residual/standalone 正调用 | 9 / 7 / 8 |
| 候选 attempted work units | 812 |
| 实际候选 inverse 调用 | 17 |
| 实际 inverse-point / iteration | 23 / 377 |
| 实际 h evaluations | 394 |
| cosh / log 级数项 | 31,520 / 50,432 |
| integer square-root calls | 2,432 |
| completed_nodes | 17 个正例节点 + 1 个 late-expiry 局部节点 |
| 候选程序计时 | 1.8449734330060892 秒 |
| 候选子进程计时 | 2.2399013219983317 秒，exit 0 |
| 独立参考计时 | 2.412508166002226 秒 |
| 独立参考子进程计时 | 2.6108195330016315 秒，exit 0 |
| 整个 supervisor 计时 | 4.901358481001807 秒，exit 0 |
| 独立参考 inverse / 二分步数 | 43 / 10,640 |
| 独立参考 h evaluations | 10,716 |

以上时间口径不同：程序内计时、含解释器启动的子进程计时、含文件核验/实录的 supervisor 计时分别保留，没有互相替代。候选程序先封存全部输出，独立 Decimal 进程才启动。候选 seal SHA256 为 `7ef53459971d73f7d8e2b07d18bf1a898ae618a02aeba0c411492bd8ed085a7e`；EXECUTION.json SHA256 为 `f15e911ff264951a6c2d275fdff8db5bbb309fff83e04ce1bd55271708fd99c9`。

## 具体关闭了什么

本次把原来尚未运行的 16 正/16 拒最小资格转为真实执行证据：有理与负平方根下界、弦边界、确定律、非二进有理数、双侧费用裁剪、非拓扑编号且非等深的树、固定较差策略、完整 critic 身份改变、单叶零 backup 与 regret 上界都通过独立参考。拒绝控制覆盖未知输入、非法端点、空矩集、共享 child、断连 cycle、缺项策略、旧 critic 和错误 action context。

N16 在已算完一个叶之后触发到期：真实 Attempt 保留 `completed_nodes=1`、`attempted_units=28`、phase=`residual_recursion`、status=`TIMED_OUT`；没有 root、policy 或 gap 返回。继续使用同一个 Deadline 的第二次调用在 `input_validation` 到期，attempted_units=0。该控制是预先声明的 checkpoint 注入；算术 work 全为 0，因为到期发生在根 backup 之前。它不声称已经测量任意 primitive 中断时延或严格的返回/落盘截止时间。

## 原目标中仍然开放的部分

这是一组固定数学输入的数值与接口资格。所有结果仍为 DENY_ALL；真实自然矩覆盖率、实际全主机费用仍为 null；模型 fit、模型 forward、原生 HIA 执行和 owner 写入均为 0。

矩摘要的身份匹配也不能保证其来自所列 child critic 的真实分布。独立源码审阅给出一个明确边界：唯一 child critic/payoff=0 时提供矩(-4,16)，虽可满足全域 MomentBox 与身份格式，却违反真实 child 支持。后继正在增加有限 child 支持相容性检查；即使相容，仍需要独立的数据来源、固定 critic 下的校准事件及实际成本证据。该边界不属于本轮 32 例已覆盖内容。

本次通过不等于自然轨迹收益提升、端到端有用工作成立、所有 Cell 自组织、foundation model 完成或权重编辑全面替代 BP。它关闭的是固定协议下这一组条件数值和失败返回资格。

## 证据目录

candidate 子目录保留 41 份 entered 与 41 份 returned 记录、RUN_ENTERED、CANDIDATE_SUMMARY 和 CANDIDATE_SEAL。根目录保留两个子进程的 stdout/stderr、PROCESS、独立参考全部 405 条检查和 EXECUTION 完整逐文件大小/摘要表。supervisor 在生成最终 EXECUTION 前核对了 93 个文件、476,102 字节；本说明是执行后附加的人类可读文件，不计入原执行计时或原文件表。
