# 主仓全文和活跃研究分支核对

**核查结论。** 当前保留输入条件化、双状态的 HCSN 事件核。用单独的事件时钟更新表示，用物理时钟管理过期和费用，用显式地址回答精确访问，用可审查的独立角色读出实施分裂。若输出只取决于低维整数线性函数，就同时保留直接整数对照。这个选择针对 Hepta 的接口和目前的对照结果。不同任务没有统一获胜的架构，更不能把目录数、参数规模、连续修改次数或代理回报当作持续改进。

## 覆盖到哪里

主干固定在 [db55ef2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/db55ef2e792dd03a86b890ce6ad3e177fbaa083f)，2026-12-30 UTC。对非截断的 38,877 个树条目按 Git 字节格式核对目录摘要，再从同一固定提交的完整公开归档流式读取。5,327 个目录、33,550 个文件或符号链接、0 个子模块，702,410,228 字节，全部匹配。按明确规则，32,650 份无空字节的 UTF-8 正文进入全文检索，其余 900 项只做字节核验。[程序](scan.py) · [结果](MAIN.json) · [正文独有命中](CONTENT_ONLY.tsv)。检索命中包含历史材料、重复记录、否定句和实验依赖，没有逐份人工判读。主干当前快照与所有历史提交是两种口径。

- HCSN 和规定的相关词组命中 4,420 个路径、3,718 个不同 blob。仅看路径会漏下 1,517 项，其中 924 份 JSON、276 份 Python、252 份 Markdown、11 个 Rust 文件。正文独有表按 blob、字节数、主题排序，保留相同内容在多个位置出现的次数。57 个命中同时涉及指定消费接口，108 个同时涉及写权。其余名称和路径的匹配规则见 GROUPS。
- 再取回 11 个 Rust 文件原文。9 个在 codex-rs，其中 [连续时间合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-neuron/src/continuous_time.rs)明确了按微秒计的单一物理时段、左端采样、保持条件和右端输出。预报目标时域与经过时长分离。[共享终端笔迹入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs)处理模型驻留与准入。两个 qualification 的 physical.rs 只承担受限的系数构造。
- [第九次主干增量](../MAIN_DELTA_9.json)核对 6 次提交 26 个文件，[第十次](../MAIN_DELTA_10.json)核对 23 次提交 133 个文件。有限状态控制的连续终值、有限网格和两类风险缩放有不同假设。有限总体区间资格的 38 个正例、10 个拒绝例不会自动取得模型资格。此次取回两组全部变更正文并按比较清单核对。
- 同日 17:05 的关联范围共 41 个可见仓库。14 个公开、27 个非公开。对默认分支头做增量比较，公开相关变化另有 HeptaTorch 和 HeptaKernel。此处不公开受限来源的定位信息，不把这些仓库的目录核对计作全文覆盖。
- 按分支名称分页取得含 HCSN 的清单，17:18:37 至 17:19:30 UTC 逐一重新读取 265 个引用。[分支头](HEADS.tsv)相对[此前 264 个头](../history_audit/HEADS.tsv)新增一条、三个头变化，包含本研究自身。时间不同步，后续提交另计。旧目录筛选的 4,665 份文档与新计数有交叉。不能直接相加。

## 三个活跃目录

|固定目录|UTF-8 文本数|其他文件|文本字节|
|---|---:|---:|---:|
|[renewal](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/97b046b487dcf2bea4227f67644edb5cf4b2a426/tools/hcsn/renewal_organ_20261229)|3,019|18|41,124,143|
|[grounded](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef178f9193f2690be3598a8f249a0b908bb9b066/tools/hcsn/grounded_stem_20261230)|597|0|8,391,062|
|[integration](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230)|287|16|6,763,471|

3,903 份文本逐份校验返回的 blob 标识和编码后长度并作主题检索，未重新执行全部外部分支实验。其余 34 份共 4,966,739 字节，从固定公开原始文件读取，另算 Git blob 和 SHA-256。压缩包使用内存只读检查，未执行其中代码。两个 gz 结果解压后分别为 548,116 和 532,313 字节。ZIP 只列条目和申报长度。其他文件不从字节一致推断推理能力。[总表](UPDATES.json)的 other 字段依次为路径、长度、Git 对象号、检查状态及 SHA-256。其余可选字段为解压后长度、摘要和记录数，或 ZIP 项数和总长度。分片 TSV 保留路径、Git 对象号、长度及检索分组。其他分支继承过来的本研究文件不当作独立复现。

## 哪些证据改变了工程选择

1. renewal 的 [RSI 索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/97b046b487dcf2bea4227f67644edb5cf4b2a426/tools/hcsn/renewal_organ_20261229/RSI_STATUS_ZH.md)给出第四组 768 条语音中 675 条集合正确，低于原始声学两条。第三组的提升仍损失两个原正确。端侧笔迹对照含模拟器，设备类型和启用的读出须单列。
2. grounded 的[策略顺序实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef178f9193f2690be3598a8f249a0b908bb9b066/tools/hcsn/grounded_stem_20261230/ORDER_RESULTS_ZH.md)在 47 轮改了系数。后 32 组持续更新成本 4,298，不更新 4,296，最优固定 4,287。网页语义片 22/38 正确，有一个新错点。三种规模不能按参数量排序。我们[独立推导并复算](../action_certificate/README_ZH.md)了其中单事件动作域，七个分数在声明算术条件下均为小整数线性函数。
3. integration 的[时间变换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230/THETA_CLOCK_PARAMETER_FIELD_EDIT.zh.md)需要对固定物理终点联合转移状态、终点和费用，并约束时钟对权重的显式依赖。固定操作步的变更可能改变物理暴露。[合成 NDU](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230/BOXED_NDU_WEIGHT_PROGRAM_RESULTS.zh.md)的 12 个非零目标是有限响应界在两组基点上的资格，没有实测开放任务正收益。
4. [角色画像复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef178f9193f2690be3598a8f249a0b908bb9b066/tools/hcsn/grounded_stem_20261230/role_audit.md)检查七族、11 角色、56 指标，在其材料里完整独立验收为 0 个角色、0 个指标。测到 3 个候选统计量，不宜跨窗口拼接。本目录相邻的 [Rust neuron 入口](../neuron_consumer/README_ZH.md)和[参数撤回](../role_bundle/README_ZH.md)分别验证了数值调用和字节承接。两者也不能相加成为独立的生产资格。

## 复验

在本目录运行第二条命令时，会读取公开主干索引和归档，约 702 MB 解压数据，重算文件、目录和内容统计。第一条命令只核对清单内部关系。额外按表顺序传入三个本地分支根目录，可复核列出的所有对象字节。

~~~sh
python3 -B check.py
python3 -B scan.py | cmp - MAIN.json
~~~
