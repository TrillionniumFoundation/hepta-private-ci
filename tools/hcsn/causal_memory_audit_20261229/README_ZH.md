# 长记忆、图像状态与主线范围复核

固定 [主线 c723cb5c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c723cb5ca5a3332da5dcca52129198a59507875b)。根目录及 23 个一级目录的 Git 树均完整，按目录分别递归，记录 26,880 项和 23,612 条文件路径。其中大小写不敏感含 HCSN 的 [2,521 条路径](hcsn_paths.tsv) 对应 2,222 个不同文件对象，按路径计 132,396,897 字节。相比 [fafda0b3](../causal_latest_20261229/) 这部分新增 31、改动 9、删除 0。Rust codex-rs 仍为 0a492d6f3207afb37e70f2963dc75603cec70870。路径清点不代表逐行审过所有内容。

对 [上一次宿主复查后的七个提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef...c723cb5ca5a3332da5dcca52129198a59507875b) 分别核对净新增 27 份文件。按新增补丁重建文本和空文件，Git 对象标识全部吻合当前树。[范围](scope.json) 登记来源，无运行路径或机器信息。并非所有相关目录包含 HCSN 字样。只抽取 [数字](numbers.json) 和重算算术，未打开原实验的私有检查点、训练集、独立设备或完整逐窗结果。

## 对选型的影响

1. [新书确认](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c723cb5ca5a3332da5dcca52129198a59507875b/research/ndu_portfolio_continuation_20261229/useful_memory) 3 个种子共 12 次训练，每次确认 173,278 个目标字节，全部落后于仅按训练数据计算的双字节统计 2.337202 nats/byte。快慢混合比快速组分别多损失 0.058135、0.019088、0.024516。两种慢通道的六次结果在间隔 256 字节后，正确前缀都比错误和无前缀差。快速组和 GRU 在这两个差值上为零。故把时间常数拉长不足以作为晋升依据。另行登记 [可寻址写入](../causal_lag_20261229/PLAN_ZH.md)，明确分开记得什么、何时读取、是否值得读取。
2. [图像支路](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c723cb5ca5a3332da5dcca52129198a59507875b/research/cell_system_review_20261229/validation/NATURAL_IMAGE_INCREMENT.md) 的 256 幅留出图像上，HCSN 正常重建 MSE 0.064735，比 MLP 的 0.074585 少约 13.21%。但状态宽 128 对 41，稠密乘加 312,832 对 65,969，约 4.74 倍。第 8 类仍落后。状态置换或清零导致退化。它支持在编码器后保留可检查的状态瓶颈，不能据此断言三档直接赋权基座已有多模态能力。该支路的参数是另外训练的。原记录还指出保存小切片时包含底层整批存储的问题。
3. [条件控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c723cb5ca5a3332da5dcca52129198a59507875b/research/cell_system_review_20261229/validation/CONDITIONAL_CONTROL_INCREMENT.md) 已有受限解析问题的数值资格。对原冻结的 5 份缺件，后续说明报告找回同摘要的本地文件，当前固定树没有对应 residual_hcsn_replay_20261229 路径。不能把已恢复原件的说明当成可按这个远端提交独立重建的证明，也不能推断已通过与旧控制器的比较。

运行 `python -B review.py` 可核验路径增量、摘要数字的分母及以上涉及的比例。七个提交是固定复查范围，后续主线变化不回写该记录。
