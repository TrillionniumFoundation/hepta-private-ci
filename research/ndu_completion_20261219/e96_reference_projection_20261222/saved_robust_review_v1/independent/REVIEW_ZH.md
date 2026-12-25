# mixed96 保存标量鲁棒诊断的独立窄静审

## 结论与范围

所审两项新核心未发现确定阻断。这是源码审阅，未 import、执行或改动候选，未解压实际 TRACE/CE_TRACE，未运行 Fraction、模型、AD、LP、exp/log 或 H 作业。本结论不等于实际 1536 行已通过。
候选源码清单 SHA256 为 fe883ac2873a66a3339b14c26ec7db895bb5bf04649039e2b3378e54b18e5705。
完整读取两新核心、清单、原 Fold/鲁棒核和资源/协议，共 7 件 41884 B；末次全文读取逐字相等。精确路径见 SOURCE_BINDINGS.json。

## 逐行来源和完整性

mixed_saved_rows.extract 逐一核 TRACE 与 CE_TRACE 的 seed、input_index、identifier、complete 和两角色集合。
TRACE 的原 endpoint 必须完成、baseline_restored 为真，spec 对齐同一角色和输入。原 cheap-ready 数值、原 staged CE payload 与 CE_TRACE 的 reward/numerator 大小及 SHA256 必须逐端一致。
这里只复核保存标量和来源关系，没有重新建立 payload 对原模型的语义证明；该证据仍来自固定原父结果。
GzipRows 对每卷严格产出 32 行并核 EOF；study 对每种子读取 16 对卷，固定 512 个 ID，全部 3 个选中点不重新筛选。
成功还要求 48 TRACE、48 CE_TRACE 均完整、无 cleanup failure 和全部原件末次完整回读。异常分支不是有效鲁棒结论。

## 精确 cheap 和区间聚合

两端五项期望以约分 Fraction 解析，原 paired.expected_deltas 必须逐项等于 candidate−baseline。
Fold 重算 5 项均值、逐行及总体 MAC 差、全部 cheap 负行，与原 SUMMARY 对比；没有仅核接受布尔。
CE_TRACE 两端 CE 区间按 [candidate.lo−baseline.hi, candidate.hi−baseline.lo] 形成条件差，核原逐行差与负行标记。
所有 moment 和 CE 区间均要求同一 160-bit 格、规范有界整数和有序端点；moment 下端严格正。
512 行的 moment 端点先整数求和，再用 floor(lo/512)、ceil(hi/512) 外向相除，与原 root_moment 完全相等。
条件 CE 差同样求和及外向除以 512，与原 mean_conditional_net_CE_gain 相等；全部 CE 负行和计数独立保留。
此处没有重新计算 log；原均匀根 CE 本身仍依赖原求值实现和已保存原件。

## 固定污染集合

沿用原 npz_ce_robust.py 完整字节，epsilon 固定 1/512，eta 固定 5。
集合为 (511/512) uniform_512 + (1/512) simplex_512；不换成 TV 球。
每顶点比值用 candidate moment 上端和 baseline moment 下端，且两端用同一顶点权重。
正分母下，线性分式的最大值由有限 512 顶点覆盖；对所有顶点的上界再取最大值 r。
若 r<1，则 −log(r)/5 >= (1−r)/5 >0，代码给出的无新 log 根改善下界有效。
若 r>=1，代码只给 root_strict_gate=None / not_certified_by_this_envelope，没有把上界未认证当成真实下降。
三项 hard 向量为 −Δquality、+Δpixel、+ΔMAC；支持值为 (511 sum d + 512 max d)/262144，包含完整 512 元向量和所有最大点。
因此 hard support<=0 的判据是固定集合下的精确非增条件。旧五门不替代这四个新条件。

## Fraction 费用的独立源码计数

每行读取两端 10 个 Fraction、原 paired 5 次解析和 5 次差，共 20 次。
Fold.add 另有 5 次差、1 次 MAC 解析、1 次 MAC 累加、10 次双角色累加，共 17 次；每行总 37。
Fold 初始化每种子 11 次，三种子 33 次。
Fold.finish 每种子 16 次计算和 16 次原值解析，三种子 96 次。
单次 analyze 为 2 个常量 + 512×4 个 signed 行操作 + 512 个顶点 ratio + 2 个根下界操作 + 3×517 个 hard support 操作 = 4115 次。
完整路径总 37×1536 +33+96+3×4115 =69306，低于独立 100000 次门；返回 Fraction 位上限 16384 保留。
这不是 JSON/SHA/整数加减比较或解压内部工作量的计数；其 wall/CPU 和返回字节另记。原 import 常量 1 次另列。
新 moment 整数输入上限 4096 位，顶点 ratio 整数上限 4115 位，足以覆盖固定加权求和；超限仍 incomplete。
未知执行成本没有填零；本审阅自身不执行上述运算。

## 不在此次独审范围内

未扩展到全部 owner、runtime、磁盘、H 实际终态或原模型真实性的独立验证。
未重验原数组、原科学接受或任何遗漏历史 TRACE；未执行新数值诊断。
原选择、训练域、holdout 和生产状态均保持原声明；新鲁棒失败仍是完整诊断，不改历史接受。
Root 仍独占实际派发和 Git。
