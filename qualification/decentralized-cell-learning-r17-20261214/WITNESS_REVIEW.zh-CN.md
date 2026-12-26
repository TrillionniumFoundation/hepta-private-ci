# R17 残差核验：根代理复核与发布目录说明

根代理逐段阅读了冻结 `witness.py`、`verify_results.py`、协议、完整推导、
原始结果和独立审阅。主实现 SHA-256 为
`d7b812fe87a8a51c919f8a3da908639f35eb528563d23ab5037171b4c5d73417`，
最终原包 manifest 为
`bfbe8a22ec2f42ef6ef784ca587d10934b694d39c9dac286dcd358dd03fba939`。
此页记录源代码和数学复核，不是第二次新鲜挑战实验。

## 已核对的条件

1. 独立行界使用所有被 G 混合的 Q 行：
   `B_i = sum_l abs(G_il) max_j abs(Q_lj) + D max_j abs(T_ij)`。
   真、假残差各自严格小于 `2^55`，所以非零整数误差小于 `2^56 < p`，
   模 `p=2^61-1` 后仍非零。两次独立均匀向量的核空间概率因而至多 `p^-2`。
2. 主入口先执行形状、整数、摘要、范围和范数预检，再写入承诺文件，最后请求
   系统随机向量。这个调用顺序成立；系统随机源及远端承诺时序仍是外部前提。
3. `check_sealed` 是已准备对象的检查/重放原语。调用者自选字节和自选摘要不能
   代替可信 `prepare` 调用，也不能由此认证 owner、统计量来源或当前撤回状态。
4. 差异控制复用保留向量，只是 fixture。若恰好通过，代码保留结果并报错，
   没有重抽直到得到有利结果。重放同一结果不增加独立证据。
5. 真实旧快照的 15,607 条记录没有变成新用户样本；初次接收的 Q/R/u 为
   27,216 原始字节，未免除可信 G/T、摘要、认证和版本状态成本。

原论文及本包的归因已核对：Freivalds 的 MFCS 1979 论文、Algorithmica
《Efficiently Correcting Matrix Products》中的随机向量核验回顾，以及
Lehmer 的 Lucas 检验原文。该组件采用既有方法，不宣称新的概率定理。

## GitHub 发布目录中的命令

原包 README 保留了实验工作区的 `r17_fast` / `r17_norm_bridge` 名称。
GitHub 中同一内容的相邻目录为 `fast` / `norm_bridge`。从发布的 `witness/`
目录运行新试验时，对应命令是：

```bash
python witness.py --fast ../fast --norms ../norm_bridge/results/results.json --output results-new
```

此命令会生成新挑战，不能覆盖原 `results/`。依赖须来自同一已固定仓库树；
`fast/run.py` 会使用该树的 R13/R15/R16 已固定输入，且仍校验原摘要。

只重放原始 receipt 时，`verify_results.py` 不生成随机向量。它的输出文件也
采用 create-only，因此应在包含相同源文件和 results 的独立副本运行；副本中
不要预放已有 `VERIFICATION.json`，原包的该文件始终保留。脚本中的旧 sibling
路径仅用于“输出已存在”的拒绝控制，拒绝发生在依赖读取之前。

本页不改变冻结原包，不实施挑战服务、全局尝试账本、生产采用或共识奖励。
