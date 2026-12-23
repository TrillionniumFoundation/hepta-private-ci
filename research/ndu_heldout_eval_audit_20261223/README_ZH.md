# 固定 initial / head8 评价：新的完整原件读取器

本目录是新的 **fixed-checkpoint-eval** 读取合同。它尚未读取自然评价结果，也不运行模型。旧 b86 的媒体、树、浮点字布局和有理 CE 内核保持原字；旧 b86 / a16 的完整执行通过状态不能用于本模式。

## 核验次序

入口先核外部固定的源码清单，再从已经核对的原字节加载标准库模块，禁止导入 Torch、NumPy、SciPy、mpmath 或原神经模型。请求固定完整科学 ZIP、configuration、build receipt、原 precollect gate 回执、bank 根目录及输出位置。任何输出目录创建前，必须拒绝进入或包含原 bank、源码及输入文件；首次失败保留，不能覆盖续写。

完整 ZIP 的 CRC、每成员 SHA 和 Store 清单先行。新的来源核验检查全部 35 个运行源、原 21 科学源、整个 ENTRY 的 AST 与解压后的每个嵌入原字节。旧 BankAudit 构造函数仅用于 295 文件完整哈希及原 manifest 格式准入；本目录自己的 EvaluationBank 先选 eval 0..7，才读每个 context 的四目标、四损坏输入和 embedding，共 72 次访问。它不调用旧训练 / pilot 的 load 路径。

两份完整 checkpoint 都核固定 SHA、全部 827147 个 F32 字、19 个块、原合法域和两份完整 layout。head0 区间是 [57548,1176012)，其余所有字节必须相等。另核 flow1 的 32×16 个 feedback 权重全部为 F32 正零；这是本次冻结模型的特定前提。它支持预定的同 state、policy、计数和非文本输出控制，不能推广到任意有反馈网络。初始化、头张量和模型浮点运算均不重新执行。

## 精确算术和内容诊断

两份 checkpoint 各八棵完整树，共 16 树、1216 次序列化输出、144 个 policy 节点、1168 个叶原子。每叶先计算四个质量值，再计算

\[
G=\tfrac18\sum_m q_m+\tfrac12\min_m q_m.
\]

各深度费用为 10/64、15/64、19/64，始终在 CE 内只扣一次。该费用不包括额外 phase 计算成本。每个 context 的 73 原子 / 1024 总质量先按原 schema 和输入原字节核验，再把同一原子列表重复八次，交给未经修改的 584 原子 / 8192 总质量独立有理包络。概率不变，CE 不变；没有把原 schema 改称 pooled schema。单份 Q32 CE 与未量化 CE 的界为 2^-33，两份之差的区间在每端扩张 2^-32。这里没有抽样置信区间。

新增诊断按同一 context 输出律分别对本 split 的八个目标离线评分：2 checkpoint × 5 指标 × 8×8 = **640 单元**，保留全部 **9344 个叶—目标组合**及质量缓存。四模态和 G 的每个对角原子必须回到原质量，五个对角平均必须回到原 pooled 指标。定义 D 为对角平均，B 为非对角平均，Delta=D-B；含固定点的均匀排列的期望差为 7Delta/8。各行完全相同推出 Delta=0，逆命题不成立。

这里的文本指标是原字节编辑距离，其他指标是原整数 SSE 相似度，不将其称为语义理解。内容表不掺入输入相关费用或 CE，不选 checkpoint、不重新运行 actor、不跨 split。此 eval cohort 以前已使用，不能称为新的未见测试集或按多路径扩大独立样本量。

## 原件和完成条件

成功科学包必须恰有 130 个固定名字，加上全部输出出现所指向的去重 objects。新读取器保存完整输入 ZIP、请求、config / build / gate、全部读取器源码、前后身份、十一项新义务回执、十个矩阵、十六份叶账本和完整缓存。输出限 192 文件 / 128 MiB，结果前预留 16 文件 / 8 MiB；每份叶账本限 1 MiB、缓存限 4 MiB。

RESULT 先明确 pending，完整清单后才写最终 TERMINAL；任何后续 FINALIZATION_FAILURE 都推翻早先成功。completion gate 重新核完整目录字节和标记，不重新计算数学。真实读取进程退出 0 和完整 stdout/stderr 仍须由外层保存。

原生 28 件 artifacts、2 份 provider 日志、after-input attestation、真实 native exit 及两份耐久副本属于独立外层门。本读取器只核其预先固定原回执的 SHA / schema 及与同一 ZIP、ENTRY、identity proof 的联系，不冒称再次读取了那 30 件原件。

## 仅针对本次接线的首次资格

PROTOCOL 固定 14 组、20 个预期拒绝。完整数值正例用手造 A..H 目标：initial 的文本按行匹配，head8 恒输出 A，其他模态一致。G 表的手算 initial 是 D=1、B=3/8、Delta=5/8；恒输出 head8 是 D=B=29/64、Delta=0。全部 640 单元逐个对手算，不只比较总体均值。另核空文本仍可有正 G，但完成率必须为零。

非恒定 CE fixture 使用已经冻结的独立包络构造记录，只资格新的接线、恒等变换和拒绝边界，不重做旧 CE 内核证明。split 过滤测试的 295 哈希构造器明确是 mock；ENTRY fixture 只含一个合成源；完整 finalizer / gate fixture 的外部科学绑定明确是 mock。真实 native 环境、原 checkpoint 正例身份、35 源实际 admission、整条实际 eval CLI 及模型内部运算都不由此合成资格取代。

资格保留完整合成数据、14 组回执、20 份错误输入和原 traceback、源码前后、一个真实内部 symlink 的目标字节、完整目录名字、全 ZIP 及成员校验。上限 512 文件 / 64 MiB；symlink 不跟随，ZIP 中保存其原目标字符串，空目录名字另记在索引。故意模拟的晚失败会产生一条预期 stderr；资格通过不要求 stderr 为空。不得自动重跑。

## CLI

冻结后由外层先核 SOURCE_MANIFEST 的完整 SHA，再使用 Python -I -B，不加 -O：

- audit_eval.py --source-manifest-sha256 SHA audit --request REQUEST --request-sha256 SHA
- audit_eval.py --source-manifest-sha256 SHA gate --output OUTPUT --request-sha256 SHA --archive-sha256 SHA
- qualify_eval.py --source-manifest-sha256 SHA --output FRESH_DIRECTORY

源码与资格的实际执行必须使用另外固定的新请求；本说明不是执行回执。
