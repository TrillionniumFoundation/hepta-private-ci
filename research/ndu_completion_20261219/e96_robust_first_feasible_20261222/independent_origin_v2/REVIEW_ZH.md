# External origin v2：F1 最小修订独立复核

## 结论

本限定差分中，**原 v1 的诊断 manifest wrapper/member-table 阻断已在源码层修复；未发现新确定 blocker。** 六件 20,692 B 首末全文、SHA256、长度、version 相同。未运行任何候选、资格、解压、模型或 H；execution_ready=false 仍然保留。

这不是完整新协议的执行准入。后续 caller/parent 生效映射必须采用本版 closed_history；其余资格、装配、父子独立折叠和真实 H 仍由 Root 闭合。

## 严格差分与生效映射

主体清单：origin_review_v2/SOURCE_MANIFEST.json，816 B / a05156f2b87f28ff0310fb4b1b289a71c625f3a4c163744e8c4b0f8be9e6bd8b。

closed_history.py：11,857 B / 143caf62aed7f14e040a53066845cb15969cfc5ea03587b509dd5a31820b5337。

REVISION_02.patch：3,322 B / f6ee358ee112fb5d6ac1ad5661e62bcc5a890efe4810bb5492955befad0137a8。已用完整旧源作纯文本零 fuzz 重建：5 hunks，+17/−4，与新整文件逐字相等。这没有 import 或执行 Python。

新增 member_tables 明确区分旧扁平表与诊断 wrapper。诊断 wrapper 必须恰有 schema/files 两键、schema=hepta.e96.saved-error.outputs.v1、files 为 dict 且含 RESULT.json。原完整 manifest 内容比较及字节 pin 完全保持；HISTORY_INPUTS 未改写。

self.members 在第一个 saved 之前建立。saved、逐 trial 的 item.diagnostic 比较及 retained.source.diagnostic 都使用显式成员表，消除原正常输入的必拒绝。which 非 old/diagnostic 仍在读取前拒绝；成员文件仍受固定根、原完整 pin、whole-read 与 JSON 16 MiB 门约束。

SOURCE_BINDINGS 的 effective_origin_files 共七项：仅 closed_history 指向 v2；其余三 Python、HISTORY_INPUTS 与两个旧说明仍绑定 v1 原路径和完整 pin。全部映射与上一轮完整读取身份相等。PUBLICATION_GROUPS 仅列本版六件；未覆盖原源。

## 保持的合同

- 原两次真实 H、完整 RESULT/source/runtime/input/方向身份检查不变。
- 旧 key 全部九个顶层字段不变，每 seed 的十四字段 semantic_state 与三 RNG 记录不变。REVISION_SCOPE 只纠正旧文稿层级表述，没有重新计算或替换历史状态。
- 22 依赖非干扰合同、21 角色/完整 state_dict/eval/hooks/CPU F64、原 48 卷/1,536 行/26 数组逐字门不变。
- 894 whole reads、272 NPZ、7,616 NPY 的最长次数仍成立；900 reads、8 GiB、336 NPZ、9,408 NPY、3 GiB 原帽未改，修订不新增数据读取。
- 历史成本继续独立保留，不计作本轮 forward。新 baseline 只允许完整外部 hit；无 forward fallback。
- 原十槽、至多十四新槽、旧五门与固定 epsilon 四门的合取及未算 CE 的 None 语义不变。
- History.__new__ 后显式 __init__ 的既有 caller 保存仍保留构造失败 IO。错误 schema 在更早阶段拒绝，不能写成来源准入成功。

这些不变项的完整逐源依据在 origin_v1/REVIEW_ZH.md 与 READ_IDENTITIES.json：41 件 789,633 B 首末全文相同；v1 唯一确定 F1 及其未执行历史保留。该报告为 10,870 B / 6670f176a0e77ac384274bfe2163a166ad87c1a81f2817b8f5b1b8098271dc27，清单 713 B / 364465da4313a0e43579f9e4737915bb41e5fac7d24739cedec6d5505f61d2d0。

## 边界

本次没有重复解压旧 origin，也没有证明未来全部 origin 文件仍可读、模型状态已满足或新父端已完成。新增有限案例的 wrapper 接受与 forged-schema 拒绝仅是作者计划，不记为实际通过。真实 source publication、caller/parent 映射和最终实验结果必须另核。

全程只读原文件及纯文本/JSON/摘要比较；报告与身份为新的 create-only 文件。0 H、Git、AST、import、模型、AD、LP、exp/log、安装或控制侧件读取。
