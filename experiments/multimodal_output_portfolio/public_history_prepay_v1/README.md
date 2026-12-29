# 随机 prepay / public history / zero-tick continuation 接缝

本交付完成有限数学证明、反例、原源码对照与具体接口设计。它不包含可执行参考入口或生产Rust修改。

核心结论：

- 随机等待应按完整公开历史条件化，先混合下一真实公开边界的 continuation，再做该已知等待段的一次 Riccati flow。
- 零tick信息/费用/ACK边界用E1保持期望，但仍保真实事件顺序、结构工作、原始ns和一次费用；不能补一tick，也不能删事件。
- 一份完整trace在不同age反复条件化，不等于新增独立样本。隐藏行不可各自选动作。
- 现有graph和纯运输已支持duration0；当前限制在Cohort来源profile和live partial-observation端口。
- 第一步只闭合已选committed服务的条件估值。完整Stop/Refine根比较还需原Plan前缀、同账户完整staged菜单和实际受控来源；不放宽原point-clock验证。

内容：

| 文件 | 内容 |
|---|---|
| PROOF_ZH.md | 完整有限递归、费用与披露条件、早/晚手算及压缩何时合法 |
| INTERFACE_DESIGN.md | 版本化trace/event、私有owner、同账户数值、live delivery与原ledger接点 |
| SOURCE_AUDIT.md | 已有函数、准确可复用路径、真正缺失项 |
| SOURCE_PINS.json | 21个已读原件的不可变身份；不在本包重复嵌入原源码 |
| REGRESSION_DESIGN.md | 4组后继参考/源码测试设计，全部未执行 |
| STATUS.json | 未执行/未修改范围与恢复状态 |
| MANIFEST.json | 各成员原字节完整性 |

R1手算值：Late=-68/21，Early=-152/49，差20/147；错误平均duration模型=-32/9。E2仅数学profile。runtime_hia做过独立纯符号核对，没有执行参考。

固定输入：production ref8c17cfb0fec4a041628dd4915a8b94854d24f288，final capture bundle533bf8864837459def93190bee762d1a6d620169。没有读取或修改Root当前native执行目录，没有派发H/Cargo/模型，没有更新普通ref。原wrapper审阅8d168d1dd07a482813ad44736229f447f831227e是另一个已交付任务，不被重复计作本次执行。

新增名称全部是下一候选设计，不是现有API或空成功实现。下一步实现须先固定新增数据工作报价与host真实delivery/pending能力；欠缺这些能力时明确不可admit。
