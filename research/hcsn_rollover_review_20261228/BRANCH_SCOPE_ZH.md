# HCSN 分支范围补查

**只读 main 会遗漏近期独立研究。** 本次从 6,065 个远端 head 名称中盘点全部 253 个 HCSN 命中，针对 16 个固定 head 读取真实提交元数据并做 GitHub compare。16 个相对科学基线均有 ahead 提交，其中 1 个为 ahead、15 个为 diverged；六个日期候选相对后续观察的 main 也仍有独有提交。不能将该结果写成“全分支已审完”。

科学基线固定为 [`6f9c1d5a`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6f9c1d5adba582098378573a56cee66a112c15ec)，真实提交时间 2026-12-28 23:06:54 UTC。另观察到 main 已为 [`fd0b2670`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fd0b26709f6119c099601dc180fff146183c3639)，真实提交时间 2026-12-29 02:35:48 UTC。两者比较分别保留，不改变科学基线。

## 选择与核对规则

- 完整盘点名称含 `hcsn` 的 253 项；选择名字含 `20261227/20261228` 的全部 6 项，以及明确含 `current/currentstate` 词段的全部 6 项。`recurrent` 不按 `current` 命中，未找到显式 `new-hcsn` 词段。
- 另查 4 个有限邻近研究：12 月 25 日名字的 independent-audit、paired-renewal，以及 12 月 24 日名字的 hx-encoder、erlang-flow。
- 以上名称日期只用于选取。实际时间来自 GitHub Git commit 的 author/committer 字段；所有 compare 使用清单中的不可变 SHA。没有依据分支名宣称其为最新提交。
- 完成 16 次基线 compare，另对六个日期候选完成 6 次新 main compare；定点读取 20 个文档、源码或 JSON。用基线完整 Git tree 核对，这 20 个路径及其精确 blob 都不在基线中。

完整 head、SHA、实际时间、compare URL、计数、选取理由与未查清单见 [HCSN_BRANCH_REVIEW.json](inventory/HCSN_BRANCH_REVIEW.json)。

## 六个日期候选的实际状态

下表按真实 committer 时间排序。时间为 America/New_York；ahead/behind 均相对固定科学基线。

| 分支 | 固定 head | 实际提交时间 | ahead / behind | 返回文件数 |
| --- | --- | --- | ---: | ---: |
| `research/hcsn-renewal-evidence-20261228-09b4c80a` | [c56e4c4e](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...c56e4c4ea57792e90bbddb841669edbd8410c7cb) | 12-28 21:15:31 | 18 / 0 | 178 |
| `research/hcsn-episodic-direct-memory-20261228-594abcc` | [1452730c](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...1452730c67aef257712ea090267a82aef66c8fe7) | 12-28 17:27:03 | 16 / 17 | 61 |
| `fix/hcsn-material-inputs-20261228` | [55cbc64f](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...55cbc64fe18be113759c03a875c8c4f9d48c2348) | 12-28 15:05:31 | 21 / 17 | 71 |
| `hcsn/razr-gles-008-20261227-6e5b8fc1` | [3c6601d5](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...3c6601d5795cda3c6b44733ef306b397bd84b662) | 12-27 23:29:07 | 1 / 17 | 59 |
| `research/hcsn-direct-programmed-20261227-7ccdb09f` | [f96ac595](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...f96ac595e14585f6d0046560e5a5497211817065) | 12-27 21:29:31 | 85 / 71 | 300，完整性未确认 |
| `research/hcsn-rsi-stem-20261227-49878` | [143a05e7](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...143a05e75e0c2bc3bb2b7d23196316dff5968eb0) | 12-27 09:42:12 | 44 / 71 | 300，完整性未确认 |

另外六个 `current/currentstate` head 的真实提交时间仍在 11 月 19 日或 23 日（UTC）；它们不是“当前最新”的自动证据。四个邻近 head 的真实提交时间在 12 月 25 日或 26 日（UTC）。这十个 head 的完整数字保存在 JSON，本补查未展开其整段历史。

## main 之外的实质内容

### 1. renewal-evidence：HIA 数值路径比 main 中的仿射核更完整

这是本次 16 个候选中真实提交时间最新的 head。其 [Q29 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/tools/hcsn/renewal_evidence_20261228/q29_fields.hepta) 与 [host bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/tools/hcsn/renewal_evidence_20261228/native_fields.py)包含有界指数近似、sigmoid、Call/Put/Hit 和递推系数；配套 Q27 核处理 RMS、门控和残差。[说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_evidence_20261228/HIA_FIELDS_ZH.md)与[实际保存的三档记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_evidence_20261228/HIA_FIELDS_TRAJECTORY.json)给出了 0.1B、0.5B、1B 的完整稠密两事件核对。源码摘要与保存的构建/轨迹身份一致，本次做了四项保存证据一致性检查，全部通过。

因此，“HIA 仅有两状态仿射核”不足以描述全部已查分支。更准确的状态是：当前连接 service profile 没有原生浮点指令，但研究分支已用整数定点实现更完整的数值链。宿主仍负责装载、排布、量化、调度、整数复核和动作选择；两事件结果不证明任意长序列、普适参数域或全产品运行时。这里的固定分段物理通道也不能自动等同于原 He–Xiong 论文全部特殊函数的通用原生实现。

该分支还包含 [有限词表语义投影与拒答阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_semantic_20261228/HIA_SEMANTIC_ZH.md)及 [双宽参数场继承和有界逆写](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c56e4c4ea57792e90bbddb841669edbd8410c7cb/research/hcsn_bind_cell_20261228/README.md)；其限定条件包括固定输入编码、有限符号、单写入者和内存状态。普通生产 owner、持久日志与通用语义能力仍独立验收。

### 2. episodic-direct-memory：可修改的实际 K/V 权重记忆

[该分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/tools/hcsn/episodic_memory_20261228/README.md)添加 32 维、最多 4,096 行的精确键值记忆、代次/来源/到期/撤销约束，以及实际 MEM head 补丁。[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/tools/hcsn/episodic_memory_20261228/memory.py)与 [独立 HIA 行选择核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/tools/hcsn/episodic_memory_20261228/hia_README.md)确实存在于固定 head，精确内容不在基线。它支持结构化数值事实与受约束编辑；十一种角色事实不等于十一种角色技能，主干仍用 Torch，不能据此称通用模型训练已被替代。

### 3. 另外四条应保留的研究或工程路线

- RSI stem 的 [旧锚点保持编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/anchored_edit_candidate/README_ZH.md)提供硬约束最小范数与 ridge 的 FP64 候选、原始矩阵接受门和秩诊断；特征固定、有限锚点与未覆盖低精度写回的边界清楚。
- Direct-programmed 的 [保护子空间与结构化执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/README.md)、[首达/renewal 独立算子](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/phase_primitives.py)和 [控制与 runtime 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/LATEST_CONTROL_AND_RUNTIME_AUDIT.md)是另一个有源码的研究家族。其大量参数由小型解析规则生成，参数量不等于学到的知识量。compare 恰返 300 行时源码未出现，本次由 source index 找到确切文件，避免误判“没有源码”。
- Razr 的 [GLES 紧凑控制器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/README_ZH.md)保存 4,092 个 FP32 系数的控制器、受保护编辑和 [独立数值资格源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/core/qualify.py)。本次没有操作手机；仍依赖原 JAR 的源码覆盖层不能称全源码 APK 自举，也没有 HIA ARM64/NPU 证明。
- Material inputs 的 [材料 pin 与已打开 CURRENT 文件交接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/HCSN_MATERIAL_PINS.md)明确是已有 typed loader 的组件资格，尚未增加普通启动路由或持久模型激活。

## 覆盖边界

237 个其他 HCSN 命名 head 仅盘点、未 compare；5,812 个名称不含 HCSN 的 head 未按语义分类。11 个 compare 恰返 300 个文件且 `too_large=null`，未把它们的文件清单当作完整；没有下载全部历史、展开全部归档或重跑分支试验。ahead 是 Git 祖先关系，不能单独证明内容新颖或排除 squash/cherry-pick；本次另外验证的“基线不存在”仅指所读 20 个文件的路径和精确 blob，等价概念可能已在别处实现。

本轮没有合并、移动或修改任何分支。已查证的分支增量应进入方法论与采用评估，不能仅凭分支报告自动升格为本次新实验或生产接入完成。
