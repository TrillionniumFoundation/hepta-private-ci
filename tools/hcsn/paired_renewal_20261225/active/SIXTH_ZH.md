# 第六次仓库复核

[第五次](FIFTH_ZH.md) · [主树与分支清点](sixth_census.json) · [移动的引用](sixth_changes.json) · [跨分支源对象](sixth_across.json) · [独立研究逐项复算](peer_six.py) · [数值](peer_six.json)

12 月 25 日美东时间 22:25:44 记录 [main 918ad4a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9) 和同期 5,903 个分支头。没有新增或删除分支，移动 9 个头，包括此研究分支和独立 HCSN 研究。5,899 个提交、5,863 个不同根树，共访问 95,373 个不同目录树，含跨分支重复的文件位置 85,900,441 个，无 gitlink。主树 19,439 个文件与链接共 327,205,354 字节。与第五次相比研究目录新增 275 项、修改 7 项。按路径选取 1,238 个、仅内容命中 32 个，全部 1,270 项的路径和 Git 对象清单摘要与上次一致。

跨头按既有路径和类型规则去重后检查 15,090 个相关源对象，127,334,531 字节。8,025 个 Python 对象中 8,023 个通过语法解析，两个历史解析失败仍在。2,813 个分支头有相关路径，其中 2,566 个没有使用 HCSN 分支名。这里覆盖主树逐文件内容和跨头目录，跨头文本复查限定于相关集合。未把这些数量解释为对所有历史文件运行测试或对每一处无关源码逐行人工评审。

## 独立头进展与限制

[独立头 a35a683](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a35a68359871462c6526982ac76f621de8af5f38) 变动 298 项。以下从其原始输入和回执重新计算，未在本分支重复训练或运行独立头的原生映像。

- [HIA 五参数漂移](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/hia_coupled_drift_20261225)覆盖 48 组显式 Fisher 结果与 16 组解析 L-BFGS-B 结果，另有 6 项拒绝。逐个解包 106 个 binary64 数，以精确分数做乘法和加法，每步转回 binary64，核对输出字节。再从归档中独立读取 70 个输入对应的两套虚拟机及两套原生观察，280 项的状态、返回值及缓冲区身份均一致。两次对照使用相同产物，未发生采用。原生实现接收已计算的股权和放弃权字段，训练更新次数为零。
- [Rust 接收端 V3](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/coupled_fisher_contract_20261225)记录了 16 个真实选择的参数向量在重新打开后消费。当前 13 个交付文件与最终清单完全一致，测试快照与中间版本的 13 个摘要无变化，最终格式化后 8 个文件摘要变化。其验证记录明确未在最终格式化后复跑。因此可报告已有样例的数值一致性，不能把最终树的完整测试、普通任务采用、全程原生训练或发布授权视为闭合。
- [连续重置率局部编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/coupled_force_20261225/candidate_then_bound)取 16 个一般情形、1 个原已可行、2 个极值角和 1 个不可行情形。快速 KKT 与标量对偶的 19 个可行证书最大间隙分别为 $1.34\times10^{-10}$ 和 $4.12\times10^{-9}$。一般情形端到端用时中位 .224 和 .465 秒，SLSQP 为 .233 秒，后者记录中不带同类间隙证书。此处是在固定离散求积上的三参数局部问题。
- [不显式存放 Hessian 的读出编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free)按原程序 $gap\le10^{-8}\max(1,|upper|)$ 核对。每类五句，稠密版 6/12 收敛、6 超时，另一版 12/12 收敛。两组共同查询 5,865 和 5,866 次命中，分母 6,552。每类二十句只测后者，8/12 收敛、4 超时。独立的六个二十句实际价格条件中，逐行和批量目标均仅 2/6 收敛。逐行 4 个超时，批量 2 个超时、2 个达到迭代上限。目标投影累计耗时从 36.60 降至 5.47 秒，总求解耗时从 104.10 降至 75.68 秒，共同查询都为 3,126/3,276。未收敛结果也在原表内，不能把高命中数当作求解证书。

同一独立分支还包含非平稳的跨窗扩散分布、上界反射的长期首达流以及复位点决定的阈值。本文的[有限窗随机算子](STOCHASTIC_ZH.md)采用一个公共随机时钟的受限情形，区分期望次数和至少一次发生的概率。

~~~sh
python3 peer_six.py | cmp - peer_six.json
python3 snapshot_six.py refs/remotes/review-hcsn-5 refs/remotes/review-hcsn-6 /tmp/sixth
~~~

清点重放需要当时冻结的两个引用集、独立研究头的源与归档对象。复算检查固定提交和引用摘要，不能把后续移动的在线分支当作当时的输入。
