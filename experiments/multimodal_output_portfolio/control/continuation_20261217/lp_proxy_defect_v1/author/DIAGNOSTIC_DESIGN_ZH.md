# ROOT functions 直接运行的固定有理诊断

## 来源与现状

原三端点 producer 和完整独立 receiver 已由 ROOT 各正常执行一次。后者 job 为 1a296dd0645-d253-242a；ROOT 报告 23,181,025 checks，thetaF=null，历史 old lambda_1 保留。该正常性与全9件原字运输仍是 ROOT 的终态/接收回执范围，不由本函数重新观察。

本包只准备纯函数 diagnoseProxyDefect(bundle)。作者没有调用它、没有执行其数学循环，没有 import/AST/compile 候选或任何项目科学源。先前未发布未执行的 Python 诊断草稿已被本 JS 合同替代，不能将它当另一运行或配额。

本稿编制时已得 receiver RESULT 和 MANIFEST 的完整 byte/SHA/Git 身份，另外三份详情的具体 Git 身份待 ROOT 给出。作者曾正常 Git 查询这两个新对象，RESULT 返回404，保留该只读回执；因此不能称作者已读到这两件完整正文。实际函数会核完整文本的 bytes/SHA/Git，并核原 manifest 对详情的绑定，模板不能执行。

## 五份完整输入

固定完整文本为：

- RESULT.json；
- MANIFEST.json；
- RATIONAL_AND_QUALITY.json；
- REPRESENTED_MODEL.json；
- STRUCTURE_AND_DECISION.json。

另提供冻结函数完整 source_text 和具体 spec_text/spec_pin。函数检查执行中的 Function.toString()+LF 与提供的完整源相等，再核 source 身份。RUN_TEMPLATE 必须先核完整源 pin 后才定义/调用函数，不允许按任意外部代码片段执行。

SPEC_TEMPLATE 只允许后续填写三个完整详情 pin 与 binding_state；固定 receiver 身份、两件已知 pin、32档案 metadata 表、全部菜单和限额不能改。运行函数内部没有网络、文件、H、provider 或库调用。原路径不是访问入口，只提供已完整取得的文本。

外层 ROOT 将函数返回的完整 result_text/result_pin 或 failure_text/failure_pin 原样保全。不能只保存控制台摘要或把 failure 重新描述为科学 UNKNOWN。

## 固定位置和 cross-term

固定 candidate顺序 lambda_1、lambda_1_2、lambda_1_4；每个候选 law顺序 continuous_q、fine64_q、legacy_hamilton16；每个law context0..7、modality0..3，共288。

四套8context的32个档案身份完全固定。叶按物理action/innovation索引0..72对齐，不按可能变化的公开分组键对齐。

每个可用位置重算：

Q0=Σp0q0，Q1=Σp1q1；
M=Σp1(q1−q0)；
P=Σ(p1−p0)q0；
D=lambda×已独立接收的(A_i c)；
R=Q1−Q0−D。

精确核 ΔQ=M+P 和 kappa−Q1=(kappa−Q0)−D−R。
cross-term C=Σ(p1−p0)(q1−q0) 完全归入 M，因为 M=Σp0(q1−q0)+C；P只加权旧q0。固定采用这一约定，不按结果换分解。C不另行计算，以免把附加项重复加进 ΔQ。

另核 |P|≤(max q0−min q0)·TV，TV=(1/2)Σ|p1−p0|。不执行sqrt或新的误差包围程序。

全cohort某law unavailable时，其全部32位置仍保留、D仍计算，实际Q1/M/P/R/TV为null而非零。baseline原law完整可用是原固定参考的准入条件。已存在的个别树概率不能越过全cohort unavailable状态偷偷计算一个“局部可用”的科学结果。

## 描述性汇总，不改变评价目标

固定三类组：

- candidate×law×modality：36组，每组8 contexts；
- candidate×law×context：72组，每组4 modalities；
- candidate×law：9组，每组32位置。

合计117组、864次成员纳入。每组报告五个量 DeltaQ/M/P/R/D 的精确和、可用数、失败位置数及R的可用最小/最大值。若有unavailable，complete_group_sums=null，available_only_sums明确标为部分观察；全组D仍保留。没有新NDU、平均profile、模态权重、候选排序或阈值。

固定六类逐坐标列表：actual change负、M负、P负、R负、模型预测过门但实际失败、原kappa失败。全部模态都列，不按audio/video另挑菜单。

原 cell/partition、decision、历史比较随输出完整保留或明确引用原报告。公共分区不是DeltaQ的第三项；它对递归NDU/信息约束的作用另列。只有p/q及保存D的数据，不能唯一识别feedback、量化、曲率及未重证的VJP/Gram/方向来源。

## 精确工作量和限额

读取9344个有理叶质量、96个概率law位置。每个存在概率表都核73项非负与精确归一化。固定288个D乘积；每个可用位置4×73=292个叶乘积和1个TV-bound乘积。

如果可用位置数是n，受计费的有理乘积项恰为293n+288，最多84672。这个计数不冒充底层BigInt乘法数：程序另实际记录并封顶 integer_products=3000000、gcd_steps=100000000、need/check=2000000。

输入整数8192-bit，结果65536-bit，中间乘积131072-bit；每份报告最多2MiB，完整source/SPEC各64KiB，全部七文本最多8MiB；输出最多4MiB。规范化有理算术使用BigInt和GCD，不经过浮点质量值。

20秒是函数内部 cooperative wall guard；ROOT functions 初始yield30秒。它不是OS CPU秒数或RSS硬限制，程序不声称测到CPU/RSS。函数最终输出前的序列化/hash不包含在保存wall_ms中，但随后仍检查wall guard。资源或内容失败返回明确normal:false前缀，原科学/接收结果不改判。没有自动重试。

## 运行方法

按 CALL_SCHEMA.json 准备五份完整原文本与具体SPEC，按 RUN_TEMPLATE.js 将完整冻结源/具体SPEC/文本集合载入指定 ROOT store key，然后由ROOT一次调用。作者未进行这一步。

结果仅诊断数据关系，不能据本轮诊断直接宣布新候选、thetaF、梯度正确、全局最优或部署完成。
