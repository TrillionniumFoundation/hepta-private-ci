# Ranking 原报告编码：未执行分支的源码修复

只读审查发现 `rank_current` 对含概率、整数、bool 和 null 的报告调用 `public_canonical_bytes`。后者为公开软件输入设计，只接受字符串叶子，因此该 proposal 分支会在真实数值之后被拒绝。现改为对完整 `serde_json::to_vec(report)` 原字节取 SHA；原概率 IEEE bits、完整报告和 scorer 源码身份仍在承诺内。

此修复没有执行测试、模型或任务；状态 PRETEST。已有普通 NEXT 使用 shadow，不经过这个 proposal 构造分支，不能把这个源码问题解释为已经观测到的旧 shadow 或普通入口失败。实际旧失败和部分训练成本保持原账目。
