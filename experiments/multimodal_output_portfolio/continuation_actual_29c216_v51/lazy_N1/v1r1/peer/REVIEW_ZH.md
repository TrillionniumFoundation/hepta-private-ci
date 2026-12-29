# N1 StateWords R1 独立差分审阅

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY_TYPED_STATE_DELTA。** 对 MF `b01a273df15d8df66c3f491c61f43c87fb55d94c7ff4563be0d828cb4780bebd` 的七个新增/变更活跃模块、安装器、实际类型来源和双 F 接线完成审阅，未发现所审范围必须修复的阻断。该结论只支持根使用新 namespace 尝试运行；不把旧 df047/7c11 的失败改为通过，也不预填 R1 实际成功。

独立元数据检查 **250 项通过；33 个 .py + 4 份实际 ABI 原文 + 1 installer，共 38 AST/compile-only**。73 payload/74 源 ZIP 的完整字节、CRC/EOF、12 个交付 ZIP 成员、正式 stdin/script/packet 均核同。源 ZIP 198,364 B / `ca354bf17f5b423f14e3025e48315ba98a8a9c9395fed12841cee2d464fab0c9`。没有导入或执行候选、helper、模型、codec、目标、H 或 Git refs。

## 已闭合的确定缺陷

原完整小 receipt 保持 failed：job `1a2bf18af13-49c7-e38e` 在 `output_identity → seal` 收到 tuple 而失败。源码证明这是两种真实 ABI 混用：qvi_batch.State.arrays 返回裸数组；learned_mass_readout.StateWords 是 natural400_readout.StateWords 的同一类 alias，其 arrays 返回具名对。

新 `ld_identity.state_items` 精确要求这个原 StateWords 类型，调用原 validate，再以四个 getattr 返回 boundary/active/age/escape 的原 ndarray 引用。它另核固定单样本 shape `(1,8)/(1,8,40)/(1,8,8)/(1,8)` 与原 little-endian F64/有限门。没有 cast、copy、flatten 或数组重排。原 seal 继续绑定名称、shape 和 C-order 原字；typed Store 继续负责别名图，seal 不替代该图检查。

两条分支类型逐源追到真实生产者：Stop 使用 root_parent 的 composed_tape.readout_tape.state；paid 使用物理 _compose_state 产生的 readout StateWords，经 carried_parent 和 ActiveStep 的原对象 carry。物理 q.State 仍只用于 step/trace。因此新严格类型门与当前两分支的实际返回合同相符。

`ld_step.py` 的完整差分只有 helper import 和该一处操作数替换；其余 source 字节相同。原 ld_budget/ld_retention/ld_io 全字相同，contract 的所有既有数值/预算/计数 AST 相同。没有因为修 seal 扩大或缩小动作、event、tick、candidate 或 codec 矩阵。

## 双 F 来源和入口

来源枚举仅为已固定 08d556 V5 F 与 544fbf fresh F。configure 对实际 provider 整 MF 作完整 inventory，随后用原 58b6 bootstrap 的 19 件算法/typed/环境边界门；这 19 件在两 provider 中逐字相同。旧 F 与新 F 的请求、root、MF、ticket 均不互相改名。

admit_one 在任何 root/branch 数值计算前，对实际 provider 调用 completed_unit，核完整正常服务原件、receipt、归档，再读完整 42 captures/44 frames 与 value ticket，绑定实际 observed 原字。结果显式记录 provider SHA/kind 和 separate-normal F reuse。没有把未来 F 槽、安装成功或相同返回值当成真实 F 成功。

BUILD_BINDING 只序列化根给出的原件，最终完整来源门仍由 ENTRY 重读。两模板的实际 source root、same_point_root、checkpoint、environment、job/key/normal 均为 null，execution_authorized=false；旧 `/source` 默认已移除。根应显式填写实际同点 `/source_package`。schema、root/key、正常请求均是独立 R1，旧源不覆盖。

## 保持的计算、费用和失败边界

仍是 root/common 四块真实执行，然后仅一个 action、至多一个 event/所选 continuation；Stop 不生成 conditional candidate，paid 只一个模态 candidate 与 16 ticks。两者最后都对已选 node 的首个 missing-mask 文本槽进行原 ASCII94 适配，再走原四模态 codec。原文若沿用“visible”命名，须按实际 selected_positions 与 compose 的 missing-mask 语义理解，不能声称覆写 observed 内容。

core 18/40、codec 13、packet 5、restore 63、固定 sampler 210/214 或 OS 214/220 的原计数没有改变；实际规范费用仍由同一账本核，而身份验证/保全不构成硬件性能保证。目标读取、质量测量、native、VJP、更新、Agentd commit 都仍为零。新 owned state 返回不是部署层 owner 提交。

原 work/close/absolute 900/180/1080、normal 1140、CPU 840/900、AS 3 GiB 及所有 raw/capture/archive 上限保持。ENTRY 的工作异常先武装唯一绝对 closing 截止；source-after、typed close、sampler close、归档和 receipt 继续受同一截止。最终成功仍要求工作无错、未过期、完整 typed readback、sampler close 和完整归档；硬结束只保留已 durable 前缀。

安装器只调整新 root/key/schema、73/74/33 件数和完整 pins；create-only、全字/CRC/EOF、fsync/readback、失败 ok=false 及 120+30 绝对 150 秒关闭均保留。实际安装和科学结果仍由根正常服务原件另行判断。

全文读取：ENTRY、BUILD_BINDING、ld_contract、ld_sources、ld_origin、ld_identity、ld_step、完整 N1_TO_R1.patch、PROTOCOL/ROOT_SEQUENCE、installer；类型核对完整 natural400_readout/common，以及 learned_mass_readout alias/状态入口、qvi State、gc_forward root_parent/carried_parent 和 modal_execution prepare/_compose_state。其余继承模块以既有完整 N1 peer 为基线并在本轮核原字。逐文件 pin 和所有元数据关系见 METADATA_CHECKS.json。本审不声明已跑 Stop/paid 或新 F 组合。
