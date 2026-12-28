# 返回ABI与反向范围

## 模块与参数

model.py实现公开refinement、byte质量、H2 forward、完整policy/value reverse、两块更新、path指标、Stop与固定schedule。exact_oracle.py仅提供同费用Fraction DP。experiment.py固定训练/评价/FD顺序；records.py保全原字；runtime.py负责资源和全量归档读回；protocol.py固定常数。action_portfolio_solver.py继承a16b6bfa完整原字，本片只调用normalized_log_ce，不另运行threshold枚举。

actor参数115词：前110为5×22行优先权重，末5为偏置。只有policy参数训练。当前raw、hard字节和refinement不依赖参数，未声称生成器或encoder反传。

## forward

每个decision有96个F64词：

|半开区间|内容|
|---|---|
|0:4|raw|
|4:6|递归value、hard G投影|
|6:28|22特征|
|28:33|5 affine raw|
|33:38|5 sigmoid|
|38:43|5 head|
|43:48|5 logits|
|48:53|5 prior|
|53:58|5负指数posterior|
|58:63|5 Q|
|63:95|4 inverse，各8词|
|95:96|扣actor费前CE|

inverse8词：lo、hi、root、F(lo)、F(hi)、F(root)−input、F'(root)、input。leaf为raw4/value/G共6词。5 decision+16 leaf=576词；21项metadata包含path/remaining、exact G n/d、payload hex、word offset/count。所有节点来自实际parent refinement。

## reverse

每decision20词：seed、5 logit bars、5 affine bars、5 Q bars、4 child bars。另有21 node seeds与115梯度。

logit_bar=seed*(prior−posterior)/eta；
affine_bar=seed*(prior−posterior)*SPAN*sigmoid*(1−sigmoid)；
child_bar=seed*posterior_continue/F'(root)。

同一θ在每层直接actor路和未来value路相加。terminal bar对本参数为0；没有将feature cotangent送往不存在的可学encoder。未来若raw或feature参数化，需要另补对应链，当前资格不覆盖。

## durable原词流

RETURNS.bin每帧为两个little-endian u64长度(header/raw)，随后完整UTF8 header和原F64 bytes。header固定为[event,label,call id,earlier receipt IDs,typed结构]；完整frame SHA同时覆盖header与全部raw词。Fraction n/d为整数文本；tuple独立tag。INDEX只压缩重复索引为[offset,bytes,sha256]，完整call/event仍在原header。receipt只有在四字段、字段顺序、bytes/SHA与早期原件全同才编码为$receipt ID；可从已验证index无损恢复原四字段字典，不省略实际数据。一般dict保留原键顺序。

readback核全部完整frame SHA、raw词类型范围精确覆盖、引用只指早期完整原件、唯一call及request/return配对、完整EOF。原nonfinite词允许保全，验收随后拒绝；JSON不能把这些原词替换为null。

row、owner、forward、reverse引用分别指向完整实际返回。参数field为initial或after，与原update返回连接。codec/数学函数内部固定迭代不是单独调用；函数完整输入/输出与固定计数保留，不泛称每个内部浮点操作都有独立receipt。

public RESULT只是读用JSON投影；typed原件保持原容器与原字。path保存原payload、exact G/费/net、实际F64概率/log；external CE规范化保存log词，概率和及有限精度差另报。精确DP行区间不自动包住完整F64 actor graph，context中点值也不是严格包络。

