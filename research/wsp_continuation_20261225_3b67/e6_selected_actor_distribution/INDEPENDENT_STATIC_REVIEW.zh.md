# 固定实际 Actor 分布复核：独立只读静审

## 结论与本次范围

对原 `verify_distribution.py`（11,219 B，d7083e381a140edb7180d6a4faaef7b3cca6db1e3b75b2419ba3055c2c6dc96f）、`RUN.py`（13,629 B，067817778f87e646fbf718368702dd63984c2fa87f610ad61e8680f6b23d9286）、`QUALIFY_WIRE.py`、`test_wire.py`、tiny 请求及两份外层入口进行了只读审查，未发现阻断本次已限定方案的数学、字段或执行门问题。

本次没有导入研究模块、执行夹具、读取真实 world/NPY/候选/事件内容，也没有计算分布、阈值、模型或调用 HIA。只读源码、原始生产者对应字段以及文件元数据。具体原字身份见同目录 `SOURCE_PINS.json`。最终实际 REQUEST、approval 和真实生产者成功终态仍是以后入口的独立必要条件；本报告不授予科学执行权限。

## 实际生产者与消费字段

已与原 full Actor `RUN.py` 及 `actor_check.verify_one` 的返回字段逐项核对：`candidate`、`event_result`、`frontier_result`、`complete_rows`、`complete_worlds`、`original_checkpoint_unchanged`、`full_Actor_equivalence_verified`、`source_and_inputs_before/after`、`artifacts_before_result` 和逐行 22 个键均对应真实源码。逐行动作来自原 full Actor 的原 argmax；不是根据阈值重新生成。

`actor_rows` 的每份 gzip 绑定原 Actor artifacts 表，拼接全部 candidate action 后再与其完整 1,386 字节动作工件相等。随后核 physical ID、tick、合法动作、原 baseline action、固定参数字以及三个已通过的机器/前缀标志。原输出中的状态、分数原字和隐藏状态范围沿用已绑定 full Actor 证明；此组件不重新解释它们，也不把几项 true 文本当作独立远端身份认证。

原 COLAB 事件生产者的 `event_rows` 写入 endpoint/delta 精确键集，Fraction 以规范 numerator/denominator 字符串对象输出；消费者的 rational_object 与此一致。私有 ZIP 的 MANIFEST.json 和四份 payload 名称也一致。原累计 world-event 上限同为 524,288 项。原 event/Actor/frontier 的 after 错误均按其对应 list 合同读取；此处未套用另一个 threshold 生产者的 dict 合同。

## 根传播和完整分布等式

保存的原正占用表按完整精确 fee 节点读入；同一个 physical state 若对应多个正占用 fee 节点，实际 Actor 动作会应用于全部这些节点。其他完整支持节点仍使用原 baseline action，不从缺失行猜测动作。

对每个已绑定原正占用节点，候选动作只允许保持原动作或立即终止。共用固定环境核时，这使候选继续路径成为原继续路径的子集，合流后仍有逐节点 `0 <= mu_candidate <= mu_baseline`。新 `ae.forward` 从根质量一按实际动作传播，实际检查这个子测度关系；它没有使用后缀值、事件构造器、阈值或选择器。

旧 `forward` 的约定保持一致：STOP 收益是负累计 fee，SUBMIT 使用对应原 posterior 的两点收益再扣 fee，终止调用数是全局 tick+1。它另核 PMF 单位质量及 `E[N] = sum occupancy`，不会把总调用数误作剩余调用数。

事件读取器只累加不大于固定参数字的带符号事件，但会读完整流并核全部端点/项的格式、顺序、质量和终止哨兵。每个端点的所有项先完成后才进入下一端点；参数恰等于端点包含整批变化。最终逐世界比较完整 (reward,calls)→mass 映射，而非仅四个汇总量。其完整格式核验不等于重新核全部其他参数格的 PMF；本次只重建已选一个参数对应的分布。

128 份新根分布等权混合后才计算尾部5% CVaR、mean、calls、J，并与已选 cell 的四项精确相等。没有将各世界 CVaR 平均。固定128次新 root-forward、1,386个实际 Actor 行及所有失败前缀分别计数；原事件 PMF 和原选择只是保存证据的解码，未重复优化。

## 入口、身份与失败语义

实际入口固定六个模块，使用已核的同一 source bytes 编译/加载；bootstrap 首读和 Guard 第二次记录要求字节相同。请求、批准、输入、源全部进入 before/after。Guard 不仅比 SHA，还比文件版本与闭合读取身份。只有全部128世界完成、四指标相等、无异常且完整 after 相等时，结果才能通过。

原 producer 的完整 terminal/collection 真实性由 root 在批准中独立确认；组件只读取其原件并绑定 pin，明确不冒充 provider。最终批准需确实核这项前提，尤其不能因本次静审通过而将当前 unknown 的 event 任务视为成功。

每世界完成后立即保存其联合 PMF；异常保存当前世界、已完成数量及实际调用计数。输出工件类在每次写入前计费，RESULT 也经过同一计费门。文件/输出/after 失败不会形成完整通过；即使内层已写 RESULT，仍要求原工具成功终态和外层依赖门。

两个外层入口固定同一 Python 3.12.16 可执行原字、1,050项标准库和已映射文件前后身份；实际入口源码及控制原件也在 finally 回查。新映射只在结束时观测，未冒称拥有其运行前身份。finally 的 metadata/序列化不在内 alarm 内；协议明确依赖完整 outer 超时及可信终态，未将内计时写成全调用上界。

## 固定 tiny 菜单

tiny 仅执行 signed-event wire 函数的12次顶层请求：4次返回、8次拒绝。128个 world 字符串是人工标签；不读取真实世界，不运行 `ae.forward`。四个返回对参数0、4、5和最大字验证同一个手工分布的端点包含关系。拒绝项覆盖空流、bool参数、域外字、截断、错误项数、排序、初始质量和缺失中间 world。

该菜单提供序列化/边界资格，不替代128个真实独立根传播或完整 Actor 运行。其原源码与原 tiny 请求保持未修改；本审没有执行这12次请求。

## 结果解释边界

将来通过可连接：固定32字节候选的实际 Actor 动作 → 独立根传播 → 保存事件完整 PMF → 保存所选 cell。它不增加新样本，不选新参数，不确认域外策略质量，不授予采纳、交易或模型写入权限。本次也没有检查尚未生成的实际 REQUEST 和 provider 回执内容。

