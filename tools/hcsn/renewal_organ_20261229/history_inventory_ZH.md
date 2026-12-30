# 历史分支 HCSN 对象与源码待查清单

**固定的 258 个分支尖端中，有 44,762 个含 HCSN 路径且内容未在主线基准树出现的独立 Git 对象。** 其中 695 个命中既有系统源码索引，剩余 44,067 个。Python 清单包含 8,702 个不同的 .py 内容，分布于 254 个尖端。该清单供后续定位和核查。本次仅重建树元数据，未读取候选文件正文、运行历史代码或新增语料。

## 去重和覆盖

基准为 [b5b4cf1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5b4cf1fe2305c1c620dc2a8c77754936e439fae) 的整棵树，含 26,239 个独立内容。239 个尖端由已有归档精确匹配，另 19 个采用已保存树差异。脚本核对归档 Git 标识、内容索引摘要、尖端根树、各分支命中数和完整路径与对象对的联合摘要。这里只统计已保存分支尖端，未遍历尖端之间所有历史提交，也未计入纯删除。

| 计数单位 | 数量 |
|---|---:|
| 与主线同路径不同或新增的路径与对象对 | 47,913 |
| 上述不同内容 | 44,947 |
| 排除主线任意路径已出现的内容 | 185 |
| 主线未出现的内容 | 44,762 |
| 对应路径与对象对 | 46,714 |
| 对应不同路径 | 46,375 |
| 同一内容跨多个尖端出现 | 23,507 |
| 同一内容有多个路径 | 1,225 |

先用既有系统扩展名表重建 695 个对象和 723 个系统路径与对象对，逐项对照 system_sources_index.json。两个系统对象另有非系统路径别名，归系统侧一次。剩余 44,067 个独立内容、45,987 个路径与对象对、45,683 个不同路径，共 2,181,394 次路径与尖端关联。全量中 45 个对象通过不同别名跨越多个类别，按脚本 ORDER 只给一个主类别，详细索引保留全部别名。

## 非系统内容分类

| 主类别 | 独立对象 | 口径 |
|---|---:|---|
| Python | 8,702 | 9,143 个 .py 路径与对象对，9,010 个不同 .py 路径 |
| Cython 与其他辅助源码 | 111 | 1 个 .pyx，其余为脚本、构建、补丁、头文件等 |
| 文档 | 4,067 | Markdown、PDF 等 |
| 模型或检查点线索 | 1,083 | 明确模型扩展名，或名称含权重、训练、选中、模型等词的数组或二进制文件 |
| 其他张量及数组容器 | 1,619 | 可能含输入、预测、中间状态或模型，无法仅凭扩展名确认 |
| JSON、JSONL 等机器记录 | 18,137 | 可能含数据、配置、回执或指标 |
| 表格与媒体 | 556 | 含表格、图像、音视频等路径 |
| 归档及分片 | 7,601 | 未打开载荷，无法判定内部内容或片段是否齐全 |
| 二进制 | 300 | 其余二进制或编译产物 |
| 工作流与配置 | 252 | 配置、锁文件等 |
| 日志、摘要、普通文本及其他 | 1,639 | 分别为 1,186、280、119、54 |

按任一非系统别名计算，2,332 个内容有 .npz 路径、282 个有 .pt 路径、3 个有 .safetensors 路径。一个容器可能只是输入或评分数组，一个模型可能横跨多个分片。这些数值不能作为模型数量、权重可恢复性或能力证据。

## 代码来源与优先方向

按完整路径中的独立词段识别 vendor、third_party、upstream、copy、historical_sources、source_snapshot 等标记。分别统计所有别名都无显式标记、只有供应商标记、只有副本标记和来源标记混合的对象。

| 内容 | 项目路径候选 | 供应商标记 | 上游或副本标记 | 别名混合 |
|---|---:|---:|---:|---:|
| 非系统全部 | 43,748 | 14 | 192 | 113 |
| Python | 8,584 | 8 | 41 | 69 |

无标记不能确认自研归属。另有 747 个 Python 内容落在证据、冻结、归档等上下文，295 个有多个 .py 别名。这两项彼此可能重叠。工具只把路径来源用于排序，未剔除供应商或可能的副本。

| 可重叠方向 | 非系统对象 | Python 对象 | 优先复核的实际路径与问题 |
|---|---:|---:|---|
| 设备及动作接口 | 426 | 74 | [桌面](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/desktop_effect/gui_effect.py)、[手机](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/growth_runtime/phone/phone_host.py)应核对观测来自哪里、谁选动作、是否有独立终态回执 |
| 细胞、干细胞及分化 | 1,841 | 425 | [生长运行时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/growth_runtime/runtime.py)应核对参数继承、子代隔离、专门化增益与回退 |
| 权重编辑、反馈及 RSI | 2,758 | 451 | [编辑训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/weight_edit_train.py)应区分由人给定的写入、自动参数选择、策略自身升级 |
| 参数场理论 | 539 | 60 | [图编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/r2/parameter_field/graph_edit_v2.py)应核对约束是否进入实算及无关参数保护 |
| Theta | 48 | 15 | [隐藏状态接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/tools/hcsn/theta_hidden_20261229/hia.py)应与重置、反序、无状态和廉价状态基线比较 |
| HIA | 630 | 150 | 核对解释、原生、独立整数参考及宿主实际分工 |
| 模态与内容 | 737 | 159 | 区分读入、识别、重建、条件输出和自由生成 |

Python 有 1,086 个对象命中至少一类宽词表，225 个命中两类及以上。缩窄至明确交互词仅 18 个，生长或谱系词 25 个，明确权重编辑或可塑性词 10 个。宽词表中的 device 还可能代表算力设备，cell 可能指网格单元，edit 可能只是文件调整。保留未命中宽词表的 7,616 个对象，以便正文复核发现遗漏。链接均按本地索引选择一个确实记录过该路径及对象的提交，未在线重新拉取。

## 复现

脚本放在 tip_audit.py 同级，使用相同的 branch_heads.json、system_sources_index.json 和 results 下的分支及尖端审计记录。缓存只读两个既有压缩元数据对象。以下命令将聚合、按优先级排列的 Python 定位清单及可选详细索引写入新文件。

~~~sh
python3 -B history_inventory.py /path/to/hcsn_scan /path/to/b5_snapshot_paths.json /path/to/direct_tip_pairs.json /tmp/history_inventory_recheck.json --python-queue /tmp/pending_recheck.json --index /tmp/non_system_recheck.jsonl
~~~

Python 清单每行是路径、Git 对象、占位 0、可定位的一个尖端。0 表示该清单未声明大小。优先无供应商与副本标记的路径、多方向交叉、主题顺序、文件名直接命中、实现先于核验辅助名，最后用日期、长度及字典序固定顺序。已有缓存或既有阅读记录应另行按对象核销。详细索引每行保留对象、主类别、来源标记、方向以及所有路径和各自的完整尖端集合。其未压缩 SHA-256 为 44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed。Python 清单 SHA-256 为 8366cfa2f89796c76138de663987989c722b312e29c2adf6e52a6d06860af1e1。以上仅为可定位性和去重覆盖，实际源代码审核另计。
