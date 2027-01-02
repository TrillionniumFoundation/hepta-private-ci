# HIA 全局 NDU 门：独立保存数据核验

## 已完成结果

本次唯一独立核验退出码 0，完整 stdout 已保存。它读取既有 34 对视频终值，用 Python Fraction 的逐样本增量公式重算；没有重跑模型、生成新候选或重选权重。

固定配置为 beta=1/4、delta=1、eta=-1/4、lambda=1。该配置不同于先前 eta=原策略均值的 MM 实验，二者分别保留。

\[
\Delta G=E[(1-\beta(Y_0-\eta))(Y_1-Y_0)
-\tfrac{\beta}{2}(Y_1-Y_0)^2].
\]

独立结果与已保存 JavaScript BigInt 的一、二阶矩公式一致。基线接触误差上界、根区间约束和向保守方向的整数舍入也一致。

| 项目 | 实际结果 |
| --- | --- |
| 配对有限原子 | 34 |
| 原 HIA artifact 请求 schema | core、workload、objective、cost 四项通过 |
| 数据 schema | workload、objective、cost 三项通过 |
| 工作负载 | 固定 12 案例；u64 最大值字面量保持精确 |
| 整数余量 K | 2825674077 |
| 保守增益下界 | 2825674077 / 17592186044416 |
| 核验内部耗时 | 43605474 ns |
| 新模型 / 新 HIA 调用 | 0 / 0 |
| Core 准入 / 原生构建 / 原生执行 | 均未发生 |
| 策略激活 | 未发生 |

这一下界约为 0.000160620975，属于已声明有限视频质量终值的全局目标增益下界。完整精确分数以 RESULT 原件为准；不纳入未取得的实际费用，也不外推到总体分布或新任务。

## 舍入和执行含义

S=2^40；a、b 为原策略非负 M=E[-Y]、Q=E[Y²] 的向下量化，c、d 为候选对应量的向上量化，e 为误差、基线接触误差和阈值总扣减的向上量化。冻结的五个输入为：

[278338585508, 70463048343, 278160791486, 70372774090, 21784759]

门比较 15a+2b > 15c+2d+e。K 是左减右的整数差；K/(16S) 是扣除上述项后的保守下界。严格边界保留，舍入损失小于 35/(16S)。HIA 源使用 checked_add 组成 15 倍和 2 倍，不假设当前机器验证器支持 checked_mul；溢出应 trap，不能回绕后接受。

本次 source_execution=false 指 HIA Core 源尚未执行。独立核验脚本本身确实执行过一次，原始 executor 回执在完整包中。其 JSONSchema 依赖实际加载路径已记录，但完整依赖包闭包未固定，不能把本结果称为完全封闭构建。

## 原生运行阻断保持原身份

四个 artifact 数据保存操作已各提交一次；原始响应均为 HIA_OPERATION_UNKNOWN。随后对原身份的查询仍返回 direct SSH owner stopped; no automatic replacement。

| 数据 | 原 x230 job |
| --- | --- |
| core | 1a2d4a20a8f-5600-406a |
| workload | 1a2d4a1febc-5600-4069 |
| objective | 1a2d4a212f2-5600-406b |
| cost | 1a2d4a1e5ae-5600-4068 |

这些状态不能解释为参数拒绝、文件缺失或操作未启动。固定 host_health 探测成功也不能恢复已停止的 direct owner。原 context、candidate、import、build、native-evaluate、adopt 均未发起；继续条件是正式运行生命周期恢复后读取原 artifact 身份，不另建 key 遮盖原 UNKNOWN。

## 完整交付及绑定

- 前件源提交：f93e1b2e9c2852f7313e7a1b7d2ce165d6273d94。
- HIA 源完整 blob：1adf4fbb625cf4afeaa0363ebce01de2959c51a5。
- 独立核验脚本在执行前已保存，blob：6be1026fdb1d2ed40e4287f081df346024f3962b。
- 原输入完整字节 SHA256：07cd0d1fea9e6aa3780488eb876e87094eebf323462e968dc0ea2b00d712ec23，977789 B。
- 实际结果 SHA256：553efddf1567f88ad6584b6ef07eb2f9c8ea532a0fda6323b6dc893febfe52eb，1060 B。
- 原 HIA 未知状态完整记录 blob：037a490fb7d0abbf82d1dcae88a371f40838aeba。
- 本目录完整包保留脚本、输入、objective schema、实际结果和原执行回执。输入首次全量读取因输出上限被截断，随后以同一 SHA 的十个非重叠文本段完整接合；这只是文件恢复，没有重跑核验。

因此，已闭合的是固定 HIA 门的独立算术和请求数据契约接合；原生验证、真实费用终值与生产 owner 接入仍须各自取得实际证据。
