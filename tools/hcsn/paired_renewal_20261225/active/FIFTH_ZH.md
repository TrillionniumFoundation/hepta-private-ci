# 第五次跨分支清点和新增独立研究复算

[上次范围](FOURTH_ZH.md) · [重抓程序](snapshot_new.py) · [主树和分支总数](fifth_census.json) · [差异清单](fifth_changes.json) · [复算](peer_records.py) · [复算记录](peer_records.json)

12 月 25 日美东时间 21:38:14 冻结 5903 个分支头，新增一个、移动九个。5899 个提交，5863 个不同根树，95199 个不同树对象，含跨头重复的文件位置共 85898229 个，无 gitlink。按路径命中 2813 个头，其中 2566 个分支名不含 HCSN。

[main 6d5a8bf](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d5a8bf82d759059b71fd3bceec0faa4602bfeb6) 全部 19164 个文件和链接共 323326804 字节。与上次相比 research 目录新增 246 个、改动 2 个文件。按既有规则，路径命中 1238 个，仅内容命中 32 个。匹配条目的路径与 Git 对象联合指纹和上次完全相同。

按既有路径和类型对跨头相关源文件去重后，扫描了 [14961 个对象](fifth_across.json)，共 126494479 字节。7943 个 Python 对象中 7941 个通过语法解析。其余两个与上次是相同对象，一处缩进异常、一处语法错误。这个数字不表示已对每份实现运行测试。

## 独立分支已经解决了什么

[独立研究头 61c6697](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61c66971f670a31ff1c34cbeb8bd6af2b9824b0c/tools/hcsn) 有 223 处变化。以下从其三个实验的原始行记录重新配对、计算均值及误差。没有重新运行独立分支的训练，计时均来自各自的原始设备。

- [持续膜过程](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61c66971f670a31ff1c34cbeb8bd6af2b9824b0c/tools/hcsn/coupled_force_20261225)把 Call 和 Put 引入空间依赖的漂移，有限状态连续时间马尔可夫链允许重复触界和复位。本分支三龄通量把历史保留在两个速度与压力中，允许相反相位抵消。两者的状态、读出与求解成本不同。合成面板 48 次拟合中，解析梯度与自动微分共 16 对，终点训练目标最大差 $1.43\times10^{-14}$ 以内，解析方法快 15 对。EM 的 16 次拟合另算，不能把求导实现的比较解释为 EM 优势。
- [显式 Fisher](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61c66971f670a31ff1c34cbeb8bd6af2b9824b0c/tools/hcsn/fisher_update_20261225)在五参数、四个数据种子、两个样本量和两个初值的配对中，Fisher 对解析 L-BFGS-B 时间比中位 .69535，范围 .34518 至 2.08730，快 12/16。最多只有五个独立导数方向，仍使用监督梯度。不能由此估算上亿参数的训练时间。
- [SHD 直接优化 logits](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61c66971f670a31ff1c34cbeb8bd6af2b9824b0c/tools/hcsn/strict_output_20261225/proper_logit_edit)有 12 个条件、36 次编辑。相对只约束目标，重复计数的查询命中从 8871/11112 提高到 8968/11112，可是旧语音从 8898/15344 降到 8441/15344。两组平均负对数似然都降低。若部署要求原判别不受损，单凭负对数似然不能放行。

## 版本和接入

[独立分支的参数 v2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61c66971f670a31ff1c34cbeb8bd6af2b9824b0c/tools/hcsn/learning_contract_20261225)支持固定边界首达漂移和受保护线性读出。输入宽 1 至 4096，漂移输出为 1，读出输出为 2 至 256。绑定特征、动力学和归一化的来源。消费者重新读取已授权发布内容并计算数值。它没有让 Agentd 的普通任务自动安装这些参数。旧 hcsn_candidate.rs 在两次主树和独立树均为同一对象。独立树变更了 lib.rs 以引入新接口，主树 lib.rs 保持不变。

本分支 [34 类关系表](RELATION_HIA_ZH.md)的维度满足线性读出的尺寸限制，实际语义仍是有序词项岭回归。没有将它标成受保护的 minimax 编辑，也没有以研究数据进入发布流程。直接写入需对应的来源类型、独立评估、宿主使用权限以及重启后实际调用与回滚的证据。独立树的五次验证尝试中首轮退出 101，后四轮退出 0，另外记录了两个忽略项。此处复核其记录，没有宣称在当前主机重新编译 Rust。

复算需在本地具有两次主树、独立分支提交、原扫描器及两个固定分支清单。固定头的统计不包含逐个历史提交或所有分支的 CI 运行。

~~~sh
export PYTHONPATH=..
python3 snapshot_new.py refs/remotes/review-hcsn-4 refs/remotes/review-hcsn-5 "$OUT"
python3 peer_records.py | cmp - peer_records.json
~~~
