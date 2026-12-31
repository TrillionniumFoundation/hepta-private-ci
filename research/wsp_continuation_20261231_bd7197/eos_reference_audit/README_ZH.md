# EOS 单行编辑：官方函数与独立精确核对

官方来源固定为 `Xxxxxsun/weight-space-programming` 的 `83252b7120c8e219239e426214184c7df49f56b0`，文件 `rq2_repair/single_row_eos_patch.py`，Git blob `b5a6ba454125d56dea770ccdc5b74a02818135a7`。原始 MIT 许可随源码保存。

执行 `python reproduce_eos_helpers.py` 即可复核，不下载模型、不加载 Torch。程序从固定官方文件的 AST 原样提取 `fit_ridge`、`fit_eos_row`、`greedy_path`，与独立 Fraction 原始空间正规方程比较。四个 ridge 控制包括正交、秩亏、加权和零目标；另核验两个非法输入、固定前缀的 EOS 提前结束，以及相同 hidden key 下早期 logit 的软约束泄漏。

九个早期零变化目标和一个最终正目标共享同一 key 时，默认实现返回 `11/60`，早期 logit 也会改变。它是带惩罚的折中解，不能解释成严格零空间保持。这不构成官方算法的实现错误，而是迁移至 Hepta 时必须保留的数学语义。

固定前缀时，只改变 untied EOS 行不改变非 EOS logits 的相对次序。但 First-Passage/Reset 编辑会改变后继状态及输入，不能把该前缀结论当成有状态 rollout 的保持定理。

本目录的 runner 和 `RESULT.json` 是临时文件系统丢失后重新执行的独立核对，拥有新的源码与结果身份；没有重构或冒充丢失的早期原始报告。官方函数的字节和 Git blob 仍是同一固定版本。公开 release 缺少原论文的模型、session fits 和部分输入，因此本结果只证明 helper 计算，不代表重现论文 MATH/行为提升，更不代表 HeptaTrader 收益。
