# 旧 48 世界诊断：保存的物理分数独立核验

## 结论与范围

此次独立核验 **PASS**。读取已完成的 `terminal48-storage-r2` 六个输出包中的 `PHYSICAL_WORDS`，逐词重算原终端 decoder、合法动作 mask 下最低索引优先的 argmax，以及三个固定 η 的终端 offset。未导入原 Actor 或 offset 实现，未重建图、采样世界、拟合或重算 PMF/CVaR。原诊断使用旧 32 个 TRAIN 和 16 个 selection 世界；这些检查不提供新泛化证据。

实际诊断协议 SHA256 为 `ceb0de697d56807a53f9aa1ad1dcb733eca4e9055a5f1c5f22683c84a17b0112`。独立核验协议为 `5f56a8678b0fc4e431e4ff2a6b7eeed29aa38e990f487b846003d6c95efb820c`，核验源码为 `446f85946dcf25c70bb30c5505b5b521a18b907a639efafb9a9781c32881653d`。完整输入包身份、结果计数和资源记录在同目录 JSON 中。

## 独立重算

以保存的 binary64 `p`、累计费用 `c`、原六个分数和 mask 为输入，用 Fraction 计算三个 hinge 值：

\[
h_-=(c-1-\eta)_+,\quad h_0=(c-\eta)_+,\quad h_+=(c+1-\eta)_+.
\]

独立求出 \(A=1+\frac52(h_+-h_-)\)、\(\rho=\frac52(h_-+h_+-2h_0)\)，再一次舍入得到 \(q_4=\mathrm{RN}(-d-\rho/A)\)、\(q_5=\mathrm{RN}(d-\rho/A)\)。前三个 continuation 分数和 STOP 分数逐词保留；遍历合法 mask 时只在严格大于当前最大值时更换动作，因此保留 first-argmax。重算没有调用诊断中的 offset 函数。

| 检查 | 数量 | 结果 |
|---|---:|---|
| 原 decoder、保存 mask 与 first-argmax | 24,760 | 一致 |
| 三个 η 的单次舍入 offset 与终端对次序 | 74,280 | 一致 |
| 零偏移时六分数逐词不变 | 12,224 | 一致 |
| 世界×η 分数哈希 | 144 | 与既有输出相同 |
| 留存正占用见证中的物理动作 | 409 | 一致 |

TRAIN 有 15,371 个物理状态，selection 有 9,389 个。所有 24,760 个保存状态均同时允许 STOP 和两个 SUBMIT，且 `p != 0.5`，所以原终端 decoder 的 STOP 被至少一个严格正的 SUBMIT 分数排除。23,077 个状态满足 `|p-0.5| > 1/64`；因此若对该状态严格限制概率变化小于等于 `1/64`，仍不能达到允许 STOP 与两 SUBMIT 打平的 `p=0.5`。这是一项状态级结构事实，不等同于这些状态都被策略访问或导致根损失。

## 资源与未验证范围

一次核验正常退出。核心 CPU 2.440019208 秒、wall 2.593518469 秒；包括启动的整个子进程 CPU 2.563728 秒、wall 2.720344837 秒。峰值 RSS 29,768 KiB。实际 CPU soft/hard 12/13 秒、wall 20 秒、256 MiB、单核、nice 19；外层 wall 25 秒。源码前后身份相同。

本核验不把保存的 mask 当作重新计算的环境合法性证明，不重新确认所有增广状态到物理状态的映射，不证明原 ROG 前向的每个浮点词与此次宿主一致，不重算图哈希前像、PMF、占用或 J。它证明的是已留存物理证据的内部数值一致性；PMF 与整体效用由根节点另行核验。`Actor_calls=0`，`graph_reconstructions=0`，`fits=0`。
