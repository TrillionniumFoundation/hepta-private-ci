# R349 角点 actual 独立保存数据复核

结论：单次本地标准库保存数据审计完成，10221 项检查全过，first_error=null。没有新 NDU、root、sqrt、采样、histogram、置信带、候选导入或 H。

## 固定来源与读回

- 原 R349 archive：401397 B／9d915f4099672a9bd8f7ab3c74d96ecbc902c8298c8749c99b22d5f47f37f501，500 成员。
- 角点 actual archive：1620539 B／c311f60a39892a54200b77b58801b170ba369fe3755347d2689fa81da6007263，70 成员。
- 70 个 archive 成员与本地物理原件逐字相同；全部 named input 读前/读后和最终 metadata 不变。实际读取10659046 B，未修改输入。
- 18 行 × 16 条旧 E0 band 从原144条 moment records和两种critic原word独立重建；没有重新计算新样本统计。真 law counts 未用于见证选择或新界。

## 保存数据实质核对

1. 核完整 common anchor、16个corner及6个已保存full-support延拓，共23份完整18行law；另核24份terminal extremum单行。共438行，14016条上下moment不等式。
2. 每行重新作精确有理数 simplex、完整支持、cost、outcome次序、16个dot/slack核对；结果不依赖原记录中的布尔标签。
3. 24个保存terminal moment、variance、atom witness与原kernel attempt完整参数/区间接合。
4. 16个corner按原政策/被选child/同leaf共享规则及anchor补齐18行；root返回区间与原4次endpoint调用记录接合；difference重新按区间减法核对。
5. 四个最小值分别核 lower=min(corner lower)、upper=min(corner upper)，均严格负；未以四个不同law合成一份law。
6. 所有6个负corner的延拓都检查，覆盖Root要求的四个最小值见证。并非只按预期“4次”删去其余已保存延拓。

| seed | n | 最小upper corner | strict full-support延拓 |
|---|---:|---|---|
| 39001 | 64 | [[1, 0]] | 已核 |
| 39001 | 4096 | [[1, 0]] | 已核 |
| 39002 | 64 | [[0, 0]] | 已核 |
| 39002 | 4096 | [[1, 0]] | 已核 |

完整分子/分母和每项检查在 AUDIT_RESULT.json 原文中。包内用确定性 gzip 保留原文，解压后必须等于1230000 B／652582bd4263ca63c38a7bdd6529e390ab64b7c9b0203204b32ad0b59e230c6d；没有删去失败字段或检查行。

## 延拓系数的独立纸面核

对 Y∈[-1,0]，TV=sup事件，均值差≤TV。利用 Var_pY=min_a E_p(Y−a)^2 且可限a∈[-1,0]，方差差也≤TV。sqrt(1+x)在x≥0上1/2-Lipschitz，β=1/4，因此 |F_p(Y)−F_q(Y)|≤9TV/8。driver逆为4/7-Lipschitz，terminal单值变化≤9η/14。风险对完整child向量正边际且导数和1，故root每政策变化≤(4/7)(9η/8+9η/14)=99η/98，两政策差变化≤99η/49。
每个已保存严格负corner的上端为−d，η=min(1/2,49d/198)；逐行pη=(1−η)p*+ηanchor完整核对，所有atom严格正，全部旧E0线性带仍成立；上端−d+99η/49≤−d/2<0。此段只有有理算术和已证Lipschitz推导，没有新的NDU求值。

## 实际与边界

- 单次审计 elapsed=2.0762855570001193 秒；26914次有理wire解码，最大已解码整数343 bits。这不是CPU或所有Fraction内部操作计数。
- 旧88次非线性调用、352 trace和P160科学包围并未重新执行；本审计验证其保存端点的来源与接合，非从零证明超越函数数值正确。
- 全部原负根、pooled root1及history保留。角点负见证在共同E0中可行，足以排除“只加强旧E0松弛便必然全转正”的结论；它不是原真law的负收益预测。
- 新indicator集合仍SOURCE_ONLY，尚未据它排除任何旧见证。

## 作者侧保留

执行前仅AST与源码检查。旧未执行草稿的unpack cleanup在运行前改为保存primary并独立关闭；before源码、精确diff及before/final freeze同时保留。唯一保存数据入口实际exit0。普通Git refs未改。
