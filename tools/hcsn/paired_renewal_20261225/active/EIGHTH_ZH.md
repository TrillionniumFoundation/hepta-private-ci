# 第八次仓库核对与 WSP 结果边界

[前次范围](SEVENTH_ZH.md) · [引用变化](eighth_changes.json) · [主树与文件清单摘要](eighth_census.json) · [跨分支统计](eighth_across.json) · [独立复算](peer_eight.py) · [结果](peer_eight.json)

在 2026 年 12 月 25 日美东 23:59:20 至 23:59:26 从远端读取 5,904 个分支头。[main 49b9125](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/49b9125c1ada1a8ecf43be6065442b668c28d937) 对应树 cb25828265633589d7cc0daef9b9d0b5cd9c717d。10 个引用变化，含一个新增。独立 HCSN 审计分支未动。主树比上一轮增 144 项、改 2 项，均在同一 WSP 研究目录。共 19,611 个文件或链接，329,154,956 字节。按路径及内容筛出 1,271 项，其中 33 项只在内容命中。新增的这一项为 [E6 量纲分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/e6_core_gauge_bridge_v2/THEORY.zh.md)对原 HCSN 的引用。

跨分支头共 5,900 个不同提交、5,864 棵不同顶层树，遍历 85,923,089 次文件出现。按已有路径范围和扩展名取出 15,201 份不同源码及文档，127,951,682 字节。8,075 份 Python 中 8,073 份能解析。两个历史错误的 blob 和位置与前轮一致。这里只覆盖当前远端可见分支头。重复出现数、去重文件数和主树匹配数属于三个不同口径。本次没有逐行人工审阅所有非相关代码，也没有运行所有历史构建。

## 从最新材料能推出什么

核对[本次发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/MILESTONE_18_PUBLICATION.json)中 145 份文件的长度、Git 对象与 SHA-256，共 1,929,920 字节。[旧 HCSN 冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b69a046d886cf4c2a73c50e58197360ea15d8f5/tools/hcsn/digital_joint_20261102/FORMAL_SOURCE_FREEZE_ATTEMPT2.json)列出的 20 项也全部与原 Git 对象逐字相符。

* **原生固定正则解。** 159 参数由三块各 53 个分量组成，报告一次 HIA 求解返回。给定正定下界 $m=1/131072$ 和球乘子 $λ>0$，令解为 $x$，残差为 $r=(H+λI)x-g$。对目标 $x^THx-2g^Tx$ 加 $λ(\|x\|^2-R^2)$ 后配方，原目标次优上界为 $λ(R^2-\|x\|^2)+\|r\|^2/(m+λ)$。复算归档的有理数得到 $1.893767131234294×10^{-15}$，其中残差项约 $7.00×10^{-31}$，主要来源是球半径余量。原始 Gram 和逐训练样本的数组不在此次发布中，复核到所给标量的恒等式和记录一致性。报告的执行调用墙钟 .230 秒，精确复核 1.456 秒。未测新的乘子搜索、模型写入、模型前向和质量采用。
* **E6。** 原核是有限网格的连续时间更新过程，状态概率在两端等待、恢复并重新注入，预报特征为未来越过若干坐标的概率。它采用归一化坐标，和新股权、放弃权算子有不同的观测定义。554 个状态上的 NumPy 输出字和两种实现的动作均记录相同。核对的 24 项为 12 个坐标各两种步长，最大差约 $5.11×10^{-9}$。两次尺度变换均有四个参数字变化，最大分数变化 $3.00×10^{-14}$。记录有一次反传，零优化器步，零质量评估。
* **WeightCode。** 已选 SCAN 程序修改 803,975 个权重中的 257 个。用修好、损坏计数重算目标集合 0 → 2,563/2,568，保留集合 996 → 996/1,000。这是已选择程序的回放，不含寻找程序的成本。
* **WeightLoop。** 从记录的候选中按效用最高、并列时损失最低重算，选中一次 128 参数输出层更新。合成例子 75 个反馈、150 个查询，均方误差 .004641 → .001959。未执行模型反传，脚本使用有限差分。以上两个项目都未证明在新全模态网络中仅靠改权重获得所需的信用分配。

```bash
python3 snapshot_eight.py refs/remotes/review-hcsn-7 refs/remotes/review-hcsn-8 /tmp/eighth
python3 peer_eight.py | cmp - peer_eight.json
```

第一条依赖已保存的两份分支头，第二条需可读取上文的两个 Git 提交。已发布快照摘要仅用于核对，不能从摘要独自复原后续已移动的远端引用。
