# V1 实际 API、身份与差分

状态：实现源码待独立审阅；没有 RUN、科学执行或生产者绑定。

## 1. 入口

- unsmoothed_head_probability_bridge_v1.quantize_words(words, *, work, checkpoint, operation_limit=None)
  接一个2..256完整tuple，返回本包QuantizedRow；最大5418组单位。
- unsmoothed_head_probability_bridge_v1.quantize_rows(rows, *, work, checkpoint, operation_limit=None)
  接1..64个完整行的tuple，用同一个Meter；全部成功才返回完整tuple，最大346754组单位。
- 新求解器 fixed_law_head_multimodal_optimizer_v1 保留最新多模态V2的 Modality/JointLogLeaf/ChanceNode/PaidSupport/Problem/evaluate_at/optimize API。
  完整Problem仍必须是新namespace的确切名义类型，不能把旧对象自动重标签。

work必须是新建的内置空dict。operation_limit是0..对应公开帽的内置int，None代表该固定帽。
checkpoint必须可调用；真实调用方负责一个持久到期、覆盖整批及后续求解的时钟。
不接受外部“已验证”布尔或预造计数对象。私有Meter独立保存累计账，caller字典仅供观察。
工作类型/非空拒绝发生在本次工作初始化之前，原caller字节不被清空；其余错误保留本次entered与部分记录。
callback必须非修改数据；本模块不是对恶意同进程代码的隔离器或授权系统。

## 2. 合法行输出及失败原件

QuantizedRow保存：source_words、exact_source_sum、source_common_units_sum、counts、
probabilities、remainder_increments、work_items。所有数组为完整tuple；原F64字符串按位置保留。
probabilities在本次算法内逐项由对应counts/2^24构造，不接收caller另给的一份近似行。
.record()是有界数据序列化，不是再一次quantize，也不是来源认证。
source_authentication=false；全局真实producer、理想误差、自然校准、真实费用未知。

最终consumer应使用result.probabilities作为同一实际输出行，并将完整source_words/counts与Problem.record()同封存。
行与实际modality/context/model及标签ID的映射还需真实producer适配器；本包不伪造这份证据。
quantize_rows按给定行顺序返回，既不补缺行，也不猜其三维布局。
求解器独立核每个模态/context/model完整行；给64行并不自动证明所有应有轴均已取得。

失败时不返回半张table。work保留已完成行的记录及active_row：
已看见的规范字前缀、精确累计源质量、若已取得的完整source_sum、部分count、各attempt/completed字段。
非法未通过格式的对象由外层保留原typed输入；本算法不对任意对象调用repr或Problem.record。
Meter.fail不覆盖原异常/traceback；若其自身快照也失败则尽力置retention_failed。
rows_completed表示算术和行末检查已完成，不表示结果已持久化；return_ready仍不等于caller采用。

## 3. 精确求解器增量

| 文件 | 基点 | 差分 |
|---|---|---|
| contract.py | e83426fdcfdd747f7b4639fcb393d5f41d4d4147 | 文档与FLOOR=585/2^22 |
| interval_math.py | 2c01e690377be3a1c3eb104b18a66fda74d09bd1 | 从contract共用FLOOR；8192梯度盒；13shift；准确门错误文本 |
| optimizer.py | c2d3fe981f2159e1b3f7ea4fd287536b3f2cb560 | 新返回schema/概率域元数据/未验证producer与未知误差 |
| __init__.py | 45d5acda2d7b4bd7206858856a765a8098baafa2 | 新文档，不变显式exports |
| evaluation.py | 9c129fb4539b2fa2296596a12266810f8cb750c0 | 逐字复制，相对import接新名义类型 |
| control.py | 2f6327145a601bc3cdc58f3e7b1fd7d99ebf7830 | 逐字复制 |
| 原M9 P256三件 | 父包完整列pin | 逐字复制，参数/160bit根宽/全部迭代数不变 |

diffs中的四份patch按已保存父文逐字重构；没有monkeypatch、re-export旧optimize或跨版本名义类型豁免。
求解器仍可接该数值域内的一般合法有理行；不能据其通过准入声称它们来自新桥或理想训练头。
其严格gap仅对应declared_input，source_word_transfer_error和ideal_head_error保持None。
当前24+4计划只测新行算法与新数值域，未覆盖完整新namespace的所有optimizer支持面执行。

## 4. 固定时钟、预算与费用

多行桥共享自己的私有Meter；每个求解器公开调用仍有原本独立的Work。
同一个callback/绝对deadline不是跨这些API的累计工作账。未来外层须预留或累计每个真实调用。
本批28调用可保守预留24×5418个桥组单位和4×80M求解器reservation单位，失败不退还。
这些不同种类分别报告，不把它们相加后冒称CPU、native W或实际费用。
所有已获取模型输出、失败桥、验证、host与规划成本仍须按原时间点计费；没有“量化免费”结论。
本源码不消费provider、owner、checkpoint文件或旧receipt，也没有自动重试。

## 5. 未闭合事项

本包没有实际训练头adapter、端到端head→word误差证明、自然条件law校准或新净质量结果。
没有ROOT独立源审、具体RUN或28调用实际记录；原90资格的ROOT接受不替代本包。
64行累计cap的逻辑已实现，但固定24逐行案例不会测到完整64行批量真实执行。
需要扩大这项覆盖时必须另有明确预注册范围；本版本不暗加第29个候选。
若实际训练原型每模态有8个上下文，最多128行不在本64行/4上下文profile内；两入口按各自完整轴拒绝。
不能以两次独立64行调用冒称本profile已覆盖128行端到端接线，扩域需新的累计账与容量证明。
