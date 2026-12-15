# 来源、修订与证据身份

## 只读源

| 源 | 读取身份 | 用途 |
| --- | --- | --- |
| Trillionnium-Chain 候选 | `432b52fad4a1bfe62ea6240ee73312a57db88be6` | 原开发 V2，不是 main 已集成证明 |
| `chain/scripts/dev_clustered_usefulness.py` | `264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c` | Measurement、MixtureTerms、精确八分量资本 |
| `r17/witness/witness.py` | `d7b812fe87a8a51c919f8a3da908639f35eb528563d23ab5037171b4c5d73417` | 原 prepare 和 check_sealed |
| `r17/witness/results/trusted_state.json` | `c384fc704e0f66baedddd1e527259f0dede6c1e109aac3df7708276f08d5ac44` | 受限历史输入 |
| `r17/witness/results/honest_claim.json` | `25da991a300ab51baeadd0e691a66d97b7dcb767980c9363446ed3b78066c1f7` | 同一历史声明 |
| `r19/cost/cost_model.py` | `8cbb9d7ac7d00c204f0ce8435ca0a0ee2e5e4094ed1b28e73696d0c212fa586d` | 完整成本恒等式交叉检查 |
| `r15/audit/obligations.csv` | 按本机恢复的原 R15 文本读取 | 8、9、21 等义务编号，不把后继局部进展当全闭合 |

R18 的 gate/sparse 完整流程负性能结果以及 R19 对比表在选择增量前已阅读。本包没有重做门槛公式、三机计时、稀疏编辑或残差概率证明，并保留这些原结果的限制。

原始发布目录分别为 `qualification/decentralized-cell-learning-r17-20261214/witness`、`qualification/decentralized-cell-learning-r19-20261214/cost`。源码无复制改写；导入前先核对上述 SHA256。未改 Chain、R17、R18、R19 或主网状态。

## 开发及独立复审

最初 `PROTOCOL.md` SHA256 为 `e4c946a40371452decd06557c5eeef86381f25e39fa37af7baebc783501cdf09`。`results_v1` 是第一轮运行，`results` 是增加独立只读核对后的开发运行。它们的 FROZEN 文件保留当时输入和源码摘要，不能以当前源码冒充完全相同的原程序版本。

独立代理复审指出：Python 的同值类型不能作为原整数 JSON 的幂等身份；prepared/challenge/resolved 必须显式指向真实工作票；只读复验应从实际票据推导资本对照并核对主 Measurement。这三处修复在 `reviewed_results` 运行前完成，新增同值 float/bool 和错误执行阶段的拒绝控制。协议的“原始字节”措辞同步改为实际采用的“规范化 JSON 字节”；不是原始网络 JSON 的逐字节签名。数值预算、费用 fixture 和实验比较没有据结果调参。

执行票单位的分子、分母上限从 10^18 收紧为 V2 使用的 10^12。未知费用、超支与合计超出 V2 域都仍保守拒绝。保存结果及任何失败历史未覆盖。

独立代理随后用当前 `check.py` 只读重放最终日志，通过 39 事件、9 票据、4,096 风险前缀和 256 次精确资本更新，head 与主运行一致。该复核不是新的用户样本，也没有引入新的数值挑战。另一项 telecom 源码复审若随包保存，与此 ledger 的有效性及统计试验分开。

最终复验不需要访问网络。权威本机运行是 `reviewed_results`；其原数据库字节压缩编码为 `portable_results/database.json`，四份 JSON 原字节直接复制，`INDEX.json` 绑定这些文件。portable.py 在临时目录复原数据库后调用原冻结核验器，没有重建事件、重抽挑战或重跑数值工作。发布时保留 `portable_results`、源码、中文文档和复验回执即可；初版及中间二进制目录不必上传。
