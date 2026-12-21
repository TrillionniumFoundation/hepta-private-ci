# 固定 288 坐标纯有理诊断：独立全源审阅

## 结论与身份

完整静态审阅 diagnose_proxy_defect.js 全 470 行、作者全部 11 件 payload 和 DELIVERY，未发现阻断固定菜单的数学、接口或控制流问题。源 Git ba0437d5a36d3b5ccbcf39d67508607ba3aa6cd4，29892 B，SHA256 e4e451e175158454a848821e903097dbb5b9f143bae503ea9bdcaf69618c6651；作者 DEL a29e685f48a2e27a4fafef259f69206bf1981ba5。

结论以 ROOT 完整绑定实际五份报告、审核具体 SPEC 后唯一调用为前提。当前模板三详细输入仍为空针，不可执行。T 没有运行或编译新函数/RUN，没有计算实际 M/P/R，没有执行模型、VJP、Gram、codec、LP、H、项目测试或修改 ref。

59 项纯 artifact 元数据检查已正常完成，原记录见 STATIC_METADATA.json；不计作科学诊断。全文范围、针及调用界见 READ_SCOPE、CONTRACT_REVIEW。

## 实际原件边界

T 完整读取正常 RESULT（a2a2cc676c17d0f6633b4b89b9b1f1df3fbc73d3，8118 B）和 MANIFEST（041794afba938efc23762ce1f8abef8e5d176ff5，1164 B）。前者记载原接收任务 1a296dd0645-d253-242a 的 23181025 checks；原科学仍 PARTIAL_RESTORATION，current selected=lambda_1_2，thetaF=null，历史保留 previous_norm2d_round/lambda_1。这是原文读取，没有重跑。

MANIFEST 给出 RATIONAL_AND_QUALITY 942745 B、STRUCTURE_AND_DECISION 308884 B、REPRESENTED_MODEL 25454 B 的完整 SHA。封存时 T 未取得这三份全文和 Git 针，不声称全部五份实际数据已接收。作者历史 404/pending 原字保留，本次正常读取两个小报告作为后续事实。

## 恒等式及界

每个坐标保持同一 context/law/modality 和 73 个 physical leaves。概率 p0、p1 非负且归一，质量 q0、q1 在 [0,1]。定义

\[
Q_0=\sum p_0q_0,\quad Q_1=\sum p_1q_1,\quad
M=\sum p_1(q_1-q_0),\quad P=\sum(p_1-p_0)q_0.
\]

逐叶得精确 \(\Delta Q=M+P\)。交叉项 \(\sum\Delta p\Delta q\) 全部属于 M，不另算或重复加。对保存模型 \(A_ic\)，\(D=\lambda A_ic\)、\(R=\Delta Q-D\) 给出

\[
\kappa-Q_1=(\kappa-Q_0)-D-R.
\]

这些式和源码一致。R 只表示对保存模型的总差项，不能独立归因为 feedback、codec、曲率或未重证的 VJP/Gram/D 来源。

由 \(\sum\Delta p=0\)，以旧质量范围 \(r=\max q_0-\min q_0\) 得 \(|P|\le r\,\mathrm{TV}(p_1,p_0)\)，其中 TV 为半个 L1 距离，常数正确。公开 partition 不为无条件质量恒等式新增第三项；它对递归 NDU 和信息条件仍有独立作用。原结构诊断保留，不能通过隐藏 noise 细分风险条件。

## 字段、完整性与计数

源完整绑定 32 个档案身份、9344 个叶质量、96 个分配位置、baseline 原 96κ/Q0/signed deficit，以及 candidate 的 label/context/checkpoint/ZIP。physical leaf 顺序不被公开 key 重排。

整 law 不可用时对应 32 坐标完整保留，新 Q/M/P/R/TV 为 null，D 可记录；不拼接局部叶为有效 cohort。完整汇总与 available-only 分开。源重连保存 96 个 model changes 与 t0/t_req，没有重求 A、VJP、Gram、方向来源或 weak dual。

固定 288 坐标、每个 1 prediction product；每可用坐标 292 叶乘积+1 TV 乘积。可用数 n 时计费 \(288+293n\le84672\)。汇总固定 36+72+9=117 组，864 memberships。汇总仅描述，无新全局 NDU 权重、排名、候选、heldout 或选择。nonreg 仍诊断，原 κ 和原 decision/history 不变。

## 有理算术、预算与生命周期

BigInt 规范有理整数对，不将质量转浮点再判门。固定输入 8192 bits、约分结果 65536 bits、乘积中间量 131072 bits；最后一个是乘积界，不是所有中间加法界。

20 秒 Date.now 合作 wall、2M checks、3M 整数乘积、100M GCD steps；GCD 每 1024 步核 cap/clock，外层再核。它没有 OS CPU/RSS 强制或逐指令中断保证。每报告 2 MiB、source/SPEC 各 64 KiB、合计输入 8 MiB、输出 4 MiB。正常返回前在序列化/hash 后再 tick；保存 wall 字段明确不含最后序列化/hash。静态审阅不保证真实数据能在预算内完成。

失败保留前缀，不改原科学分类。RUN 在 Function 构造前核源和具体 SPEC；T 未执行该构造。RUN 没有内置 entered/已有结果防重放门，合同的一次调用由 ROOT 外层负责，不能称模板自身提供 replay fence。

具体 SPEC 只可改 binding_state 及 rational/model/structure 三份 report pins。ROOT 完整接收三正文并核 MANIFEST 后冻结具体 SPEC，反清空四处须与模板相同。源、菜单、预算、固定档案表及两个已知报告针不改。

## 理论文档条件

当前 proxy 为归一化平方误差，不混用旧指数 proxy。对同一个 raw head 的 \(z=s+e,\ |e_i|\le1/2\)，文档两种量化差式及 Cauchy–Schwarz 常数正确；前提是同一 s/目标/clipping-rounding，保存 payload 不能独证浮点误差或 fresh feedback。

未来 anchored soft-feedback 必须对映射和全部消费者作链式求导。实数锚定不保证 F32 字节、signed-zero 或 partition 相同。换局部起点不改原 θ0 radius、保护词和 heldout。nominal L1/box/L2 与 Taylor 界均有条件；后继仍需投影后新 Gram、真实 F32 norm、三 law/96κ。本文不证明已有 θF、来源正确性、实际部署或全局收敛。

## 封存状态

全源静态审阅完成，无需改动冻结源。实际三详细输入绑定和 ROOT 唯一诊断尚待完成。functions store 重置后已正常从 Git 恢复作者 11 件和两个小报告；此前报告写入被消息打断，未派发，不是科学执行失败。
