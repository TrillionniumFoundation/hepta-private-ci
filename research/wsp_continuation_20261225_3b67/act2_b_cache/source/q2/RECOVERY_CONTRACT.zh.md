# B-only q2：仅修正输入 wire 的恢复合同

原 q1 全部保留。实际 capture job 1a2af18e68d-d253-29b42 已可信 succeeded0，72 head/base/A/B 与缓存和来源门通过。原 capture protocol 为9c4dc34e482f63efe97f5f4d017c03ee630d2063f16867a6ba11dea7e5a70317，原binding为58d44acc6448fe86da0987ef4ec8b3b18d5eda55449fefb0b88165bbdc9b308e。q2不启动capture或新binder。

原native q1 job 1a2af1a9192-d253-29b6b可信failed1。222参考顶层、871 RN（mul436/add435）已完成，实际原B乘积与三组logits逐字门通过。错误在hia_context的workload schema。journal共6对：describe/read/3artifact completed，context rejected，无candidate/checker/emit/evaluate。SQLite contexts/execution_budgets/slots/leases均0。已发生的6次官方服务请求和参考成本不能写成0。

## 唯一 wire 差异

官方 BUFFER_SNAPSHOT 只允许封闭的bytes_hex或byte_length/fill_byte对象；kind属于BUFFER_OBSERVATION。q1错误地给输入snapshot也添加了kind。

q2读取原WORKLOAD与ORACLE，逐例核函数、arguments和完整expected。仅删除两输入snapshot的kind，共222×2=444字段；反向加回固定kind后整个对象必须精确恢复原workload。因此函数、案例顺序、输入payload、输出sentinel、所有预期状态/字节摘要、foreign export与warmup0/repetitions1未变。输出observation.buffers.kind保留，不降低官方schema。

B2_PROGRAM.hia仍为8c56bd7a204a5f15e639e95d6363979ca7ed41f0cdcb7034ef622de5ff7a744c；数学、舍入顺序、错误原字保持、逐字门和质量门不变。

## 不重算 capture 或参考

原ORACLE.private.json为410965B、SHA8b0638bbacb602ac81d675ad3df89a8fca00478f7cfa44d49ccba79bdcd9325b，按原字复用并复制入q2 evidence。全部预期与scalar_trace保持文件身份，不调用add_words/mul_words/REFERENCE_B2.expected。新coordinator已删除旧案例生成与参考执行路径。

q2新model/capture/BP/v2/RN oracle调用均0；继承capture72、参考222/871另记。完整新native资格预计Core444/native444、import/checker/emit/encoding各1；额外零负载/算术探针0。预计数不能替代实际记录。

## 原capture协议与新资格协议分离

INHERITED.py读取原protocol，以原BIND_CAPTURE.py自己的原HERE/原protocol/原job验证原capture，不把旧capture冒充为新protocol启动。它还绑定原失败native的request、nonce、exit witness、完整日志/终态、6对journal、原结果/参考计数、源/输入/缓存及封存包。新协议30输入必须等于原协议，HIA原字必须相同。

q2仅在独立2GiB/200%/nice19/420s unit执行；读实际cgroup；缺源/改字/未知终态拒绝。所有继承身份前后再核，不修改原source、原绑定或失败记录。

## 先执行非数值 schema 资格

SCHEMA_PREFLIGHT.py仅导入固定官方contract validator，不创建HIAAgentService，不发射/执行HIA，不导入Torch/NumPy。检查原q1在同位置被拒绝、已成功RN q2的481-case workload接受、新222-case wire投影接受。这是3次JSON schema检查，不是新增481或222次数值执行。

preview全文件SHA固定；未来native入口再做一次同一正向schema检查，只把同一原字交给官方artifact/context路径。schema-only结果是准备证据，不能当作算术资格。

## 封存与批准边界

q1完整私有包944259B，SHAf0a7a91f715092b2e504485949ab2f8348cd3bce518270ba8bfef285fb46ef03，167成员，含30原输入、实际cache、源/协议、参考/错误workload、journal/DB、4个durable job。

q2新源码/协议与schema-only结果须先交root审，未获这个freeze批准不启动新native key。失败/未知保留原身份，不自动重试。仍是72旧曝光行与预定失败控制，无新holdout、质量提升、native软最大值或完整native model宣称，未接入正式Runtime quality role。
