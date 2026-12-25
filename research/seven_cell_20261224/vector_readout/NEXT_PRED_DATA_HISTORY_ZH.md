# Metro 候选数据的有界历史核查

核查日期：2026-12-25（America/New_York）。本文件为 [下一轮 PRED 协议](NEXT_PRED_PROTOCOL_ZH.md) 补充数据使用历史证据；该协议仍未运行。

**结论：在下列固定提交、已缓存正文、指定索引和运行清单中，没有找到 UCI 492 / Metro Interstate Traffic Volume 曾被下载、训练、选择或评分的确证。此结论不是“项目从未使用过 Metro”的证明，也没有赋予它全项目未见数据的身份。**

确实找到的当前 Metro 记录，是本轮尚未执行的预测协议。默认分支代码索引的一个 `Metro` 命中，经读原件确认是 mock 工具描述中的 `metronome`。两个较早的 forecast 分支原文研究的是两状态 HMM；另一个提交标题中的 `traffic` 指报文字节量。已核对的本轮真实数据执行清单绑定 UCI 849 和 UCI 864。

本核查未下载 Metro 原始数据，未拟合、预测或评分，未重跑 Tetouan / SITE 的任何科学程序。只核查元数据、代码、文档和清单；不展开所有远端 heads 的全部历史。

## 1. 检索对象与固定范围

远端 `refs/heads/main` 经 `git ls-remote` 回读，仍为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`。本地树枚举与默认分支代码索引结果均对应这个提交。

检索词覆盖 `Metro`、`Metro Interstate Traffic Volume`、`Metro_Interstate_Traffic_Volume.csv.gz`、`C5X60B` / `10.24432/C5X60B`、`UCI492` / `UCI 492`、UCI `dataset/492` / `static/public/492`、`ATR301` / `ATR 301` 和 `traffic_volume`。完整名称的本地表达式兼容空格、下划线、加号及 `%20` / `%2b`；匹配忽略大小写。

本地采用 `GIT_NO_LAZY_FETCH=1`，先 `git ls-tree -rz` 枚举路径，再检查缓存 blob。正文候选包括源码、Markdown / RST 文档、TOML / YAML，以及文件名带 manifest、index、catalog、registry、source、protocol、identity、provenance、inventory、metadata、summary、readme、receipt 的 JSON / JSONL / TXT。未将 CSV、NPZ、ZIP、gzip 数据或封存科学归档作为正文打开。

每个 blob 限 1 MiB，全部去重正文限 64 MiB；本次没有触及这两个上限。缺失 blob 保持缺失，没有为了填齐覆盖而触发部分克隆下载。统计如下，重复出现在不同提交的同一 blob 不重复计入总量：

| 固定快照 | 路径总数 | 正文候选路径 | 实际读取正文 | 未缓存候选 | 数据标识命中 |
|---|---:|---:|---:|---:|---:|
| main `c85ff8b89a71` | 18,326 | 12,567 | 544 | 12,023 | 0 |
| seven-cell-credit-transfer `68d5180bbc96` | 19,165 | 13,126 | 1,058 | 12,068 | 0 |
| seven-cell-robust-credit `546cc15113cb` | 18,983 | 13,008 | 555 | 12,453 | 0 |
| cell-mem-credit `77db76adc3fd` | 18,570 | 12,737 | 618 | 12,119 | 0 |

四个快照合计实际读取 **1,074 个不同 blob、9,705,540 字节**；各快照分别读取 6,532,365 / 9,485,332 / 6,638,603 / 7,318,100 字节。表中的实际读取数是字节检索覆盖，不是对每行代码进行语义审计的声明。四个完整路径清单也没有上述数据标识命中。

完整 SHA、检索正则、缺失范围和补读来源在 [机器可读核查记录](results/metro_history_probe.json)。原始本地扫描输出及检索脚本保留在任务 scratch，未复制整个索引或科学数据到本目录。

## 2. 默认分支索引命中已读原件

GitHub 代码索引仅搜索默认分支，不代表全历史。以下八组查询返回空结果：`Metro_Interstate_Traffic_Volume`、`C5X60B`、`UCI492`、`Metro Interstate`、`ATR301`、`traffic_volume`、`UCI 492`、`ATR 301`。

第九组 `Metro` 返回一个文件：[search_tool.rs 固定提交原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/core/tests/suite/search_tool.rs)。已获取完整 65,076 字符源码，blob 为 `3e1e79b4ff326918b6ed1a037bc088d609c9ff85`，并阅读命中上下文：

- 第 1744 行是 mock 查询字符串 `saffron metronome`。
- 第 1778 行是同一动态工具的提醒工作流描述。
- 所属测试检查工具名称、描述、namespace 和 schema 搜索；未提及 UCI 492、站点、交通数据文件或数据加载。

因此这是前缀索引误报，不能作为 Metro 使用证据。该远程补读文件单列于证据中，不混入上节的本地缓存统计。

## 3. 既有研究索引没有提供 Metro 使用原件

另外固定到相同 main 提交，完整获取并检索以下七份 JSON 原件。每份均未命中数据标识；这里只读取清单本身，不把清单引用的正文、归档或结果视为已经审阅。

| main 下的文件 | 本次确认的内容范围 |
|---|---|
| `research/hcsn_audit_20261221/ARCHIVE_MANIFEST.json` | 既有 HCSN 审计范围、23 个归档条目、52 个 source snapshot member 描述 |
| `research/hcsn_audit_20261221/baseline_delta_evidence/SELECTIVE_SOURCE_MANIFEST.json` | 四份既有报告的选择性读取清单 |
| `research/hcsn_audit_20261221/evidence/HCSN_Branch_Additional_Sources_20261221.json` | 7 个来源描述 |
| `research/hcsn_audit_20261221/evidence/HCSN_Branch_Deep_Sources_20261221.json` | 15 个来源描述 |
| `research/hcsn_audit_20261221/evidence/HCSN_Branch_Result_Sources_20261221.json` | 6 个来源描述 |
| `research/hcsn_audit_20261221/evidence/HCSN_Branch_Reviewed_Sources_20261221.json` | 24 个来源描述 |
| `research/hcsn_audit_20261222/HISTORY_PHASE_FINAL_MANIFEST.json` | 146 个文件描述；范围是三个指定 HCSN history / phase / refresh 目录 |

第一份清单明确区分：当时记录 5,844 个 heads，比较 261 个 tip 的树；52 条选定来源涉及 15 个 tip，另 246 个 tip 仅做树比较；未扫描归档，也未语义审计全部分支。其 55,561 行压缩内容索引此次没有打开。不能把这些旧数量加到本轮正文覆盖数上，也不能把旧审计名称中的 history 解释为全部项目数据使用历史。[原始范围声明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/research/hcsn_audit_20261221/ARCHIVE_MANIFEST.json)

本轮已有 inventory 的 5,920 个远端 head 名称中，按 `metro / traffic / forecast / seven-cell / cell-system-audit / energy / temporal / data-registry` 筛出 20 个相关名称，用来定位候选来源；它不是这 5,920 个分支正文或历史的检索。

## 4. 三个未缓存树的远程定点补读

本地对以下三个固定 SHA 的树读取返回 `not a tree object`，故未加入第一节的完整路径枚举或缓存正文统计。随后通过 GitHub 获取各 tip 返回的文本 diff 和一份确切原件，补足有界来源判断；未递归遍历父提交。

| 固定 tip | 本次原件与判断 |
|---|---|
| `e9df078d4874ff2c9a10852940f56e5ec9eabdd3` | [Delayed forecast README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9df078d4874ff2c9a10852940f56e5ec9eabdd3/qualification/cell_hmm_delayed_forecast_20261208/README.md)：固定两状态 HMM，8 个噪声观测预测未来隐藏状态；描述已生成轨迹及失败研究的证据边界。不是 Metro 下载或交通预测记录。 |
| `bd2b4c164c508945e52823e6c98bbbb2261313cd` | [Observed forecast 诊断 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd2b4c164c508945e52823e6c98bbbb2261313cd/qualification/cell_hmm_observed_forecast_20261209/last-observation-diagnosis/README.zh-CN.md)：研究既有两组 32 标签、二元历史及 256 种历史的积分；不含 Metro 标识。 |
| `485b2e0027682049ffa49a5a799a30f22d10fb7a` | [PAIRS_PLAN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/485b2e0027682049ffa49a5a799a30f22d10fb7a/research/cell_utility/hia_online/PAIRS_PLAN.md)：tip 标题的 half traffic target 指累计边界报文输入输出字节预算；正文不是交通数据集研究。 |

三个返回的文本 diff 分别为 280,029、17,288、434 字符，均没有数据标识命中。没有下载其中列出的科学归档，也不把一个 README 或一个 tip diff 推广为整条分支历史未使用 Metro 的证明。

## 5. 能确证的本轮记录

**Metro 目前是新提案记录。** 新增本报告与核查记录之前，对当前工作树 `research/seven_cell_20261224` 的 Markdown、Python、Rust、HIA 和命名 manifest 检索，命中只来自 [NEXT_PRED_PROTOCOL_ZH.md](NEXT_PRED_PROTOCOL_ZH.md)。该文件的 Git 记录从 `c0b1cdbe751572b79b35dcffb1b25945dc02c144` 的预注册提案，到 `4aaa00eba8da1eb149821c25ad42a999d5432283` 的数学审查补充。核查时内容 SHA-256 为 `05f6f1604e8f76407c5197a7a41c88c2723318fe493c9ea3084bbb147732737c`；其中明确写明尚未运行。该文档的存在不能算作数据已经用于训练或评分。

**本轮两份真实科学执行清单可追溯到其他 UCI 数据。** 已读取 [Tetouan source manifest](results/tetouan_source_manifest.json) 和 [SITE source manifest](results/site_source_manifest.json)，并核对它们绑定的冻结脚本：

- `experiment_tetouan.py` SHA-256 `004255bd27b8385e7a58fff6f00ff5bc5536948880ff4efbad09648adf835ceb` 的下载常量为 UCI `static/public/849/power+consumption+of+tetouan+city.zip`。
- `experiment_site.py` SHA-256 `2e31ac6dd7e94f06de6b748ec3606c59b4c8b325f5d4435bbad7ff74ecb8f2c5` 的下载常量为 UCI `static/public/864/room+occupancy+estimation.zip`。
- 两份清单均绑定原冻结协议 SHA-256 `5b5b3eb463312f446a8e83eccc02decc8cb01b6801d7ac59745998a5f893ebfe`，记录科学子进程 exit 0；Tetouan 的外层 artifact 合同失败及恢复边界仍按 [DATA_RESULTS_ZH.md](DATA_RESULTS_ZH.md) 保留。

这些是 849 / 864 的真实执行证据；这里只用它们核对数据身份，未重新取用 final 分数作方法选择。它们不覆盖其他分支、用户机器或未登记的云任务。

## 6. 这次核查关闭了什么，留下什么

已经把“数据身份历史完全未知”收窄为具体事实：四个固定快照的限定正文范围未见相关标识；九组默认分支索引查询的唯一命中是已核实误报；七份既有索引和三处相关 tip 补读未提供 Metro 使用原件；当前命中是本轮未运行提案；已核对运行清单使用 849 / 864。

仍未知的是未缓存正文、其他提交历史、重命名或去除标识的派生数据、仓外训练与云执行，以及尚无可比对内容摘要的 Metro 原始载荷。本报告不为这些未知项填入“没有使用”，也不要求为了证明一个无限范围的否定命题继续扫描全部 5,920 个 heads。

因此本次有界核查已经结束，但**严格的项目级“未见独立确认数据”结论仍不成立**。下一轮协议及数据访问限制保持原状；没有据此自动启动第二次 final、替换候选数据或放宽独立性声明。
