# Worker T=1 phase 独立科学与数据审阅

日期：2026-12-27。范围是四份只读源码，不读取 worker test 标签或交易模型 test 结果，不修改被审源码。审阅结论：**未发现阻止当前 prepare／训练分区选参的统计泄漏或重复加权错误。** 实际角色 artifact 的数值一致性仍需设定验收门槛；现有代码只报告某些误差，不能直接声称已通过该门槛。

## 固定待审版本

目录 `/tmp/hcsn_stem49878/worker_cost_phase/`：

| 文件 | SHA256 |
|---|---|
| common.py | 46cb20fb46b4bed2d8a78c3ecda7ed9d244662f5c86cc156e01957176003737d |
| data.py | 2e471bf3886198232dc2c8ce4fb89a39311b149b125cc91367bdc0a123191b5e |
| fit.py | 18ea33b015c5155cde0376afa9376d90b867b3db85e152eecddeacc039ab4d67 |
| phase.py | c2fb5252875f848440599bcbaa6437c3e6923f03c05c30254b77679726b5db3d |

phase.py 包含完成缓存的幂等检查；相较最初审阅快照只新增该部分，差异已经复核。

## 已核查的主要事项

**白名单与删失。** prepare 校验冻结 NPZ SHA，读取 TRAIN／development indices，未载入 test indices、test 目标或 metadata_json。selected_rows 仅反序列化指定行。两类监督 mask 必须全部有效，时长必须等于 end-start，退出必须为 0/1。基础数据按完整 SHA 锁定，原先的删失与未知标签筛选保持不变。

**时间 fold。** 内部区间固定于 Dec 4/7/10/13/16 UTC。每组使用 all_train 元信息中的最早 start 与最晚 end；跨 fit/validation 边界的请求组整体排除，不把同组片段分到两侧。fit 累积先前时间段，validation 为后一时间段。资源 normalization 每 fold 独立使用 fit 的有效资源值；head 中的标准化、SVD、ridge 与 IRLS 也各自只读对应 fit 数据。这里仍是归档 timestamp 定义的回顾性资格，未证明实际历史 label publication 时点；plan 已保留这一范围。

**缓存与权重。** GPU cache 的 unique 输入来自各 fold 归一化后的 Q24 features，可以包含 development 的特征；模型和 frontend 在 collection 中固定，cache 不计算跨分区标签统计。fit 用 feature_index 分组时保留 counts、sum(log duration)、sum(nonzero)。ridge 以 sqrt(count/n) 构造矩阵，IRLS 用每组 binomial counts，保持每次物理执行等权。候选选择使用 request-group 平均 loss，这是明确的评价加权选择，与拟合每执行等权不同，并非悄悄丢弃重复行。

**development 边界。** fit 在 selection.json 与 head_patch.npz 落盘之后才打开 final_validation 并计算 development 指标，未根据 development 选择 alpha。prepare 已经读取、校验、转换并转存 development 标签，因此“development 从未在选参前打开”不准确；正确表述是“prepare 做白名单 staging，fit 的选参／参数拟合不使用 development，指标读取在冻结 selection 后”。这项措辞更正不会改变当前统计隔离。

**输出与模型范围。** duration 是投影为非负的 log location，再以 expm1 转回单位；没有冒充 arithmetic expected duration。退出概率以 qualified uncensored durable completion 为条件。runtime 区分新 16 维 worker frontend、完整 latent 与新 cost/exit heads，返回 advisory/abstain、无原生 owner receipt、无旧 quote 读数。body 和 frontend 冻结，仅编辑 readout；这项实验应称新角色 readout 适配，不能称全 core 在 worker 域重新训练。state 明确 cold T=1，不冒充历史时序学习。

## 需要在 artifact 资格前关闭的具体事项

1. **head 数值验收未 fail closed。** materialize 对 hidden 要求差异为 0，但 GPU/CPU head probability、log location 和 metric 差异仅写入结果，没有预声明阈值或拒绝条件。建议冻结可接受误差与超限行为，再运行真正 artifact 资格；不能用“打印了差异”替代验收。此项不阻止准备数据或训练分区选参。
2. **materialization 的 feature receipt 绑定可补强。** fit 已把 feature_receipt 保存进 selection，但 materialize 另读 features/arm.json，未显式要求它等于 selection 内的 receipt，也未重新检查其 plan SHA。应与被冻结 selection 的 receipt 做全字段／摘要一致性比较，使用其绑定的 parent、cache 和 profile。当前正常不可变文件路径没有已发生的错配证据；这是所宣称 artifact lineage 的完整性检查缺口。
3. **时序可观测性不可从当前 T=1 资格外推。** source start/end 是 producer 时间，缺少历史 observer arrival 序列；若后继模型把先前 completion 作为历史输入，必须采用单独事件合同。当前代码已经声明回顾性、单步范围，不要求为了 T=1 停工重做历史数据。

## 独立数值核验

另用明确 synthetic 的独立小 fixture：45 次呈现、7 个不同输入、不等重复次数。展开全部行的 ridge 直接解与被审压缩实现的预测最大差异 **1.3322676295501878e-15**；以完整展开数据重新计算 logistic 正则目标梯度，最大绝对值 **4.126771621170246e-09**。六个 alpha 均通过。该核验只验证代数与执行次数权重，不是实际任务效果。

完整证据：[WORKER_PHASE_INDEPENDENT_NUMERICS.json](WORKER_PHASE_INDEPENDENT_NUMERICS.json)。没有 GPU、真实 dev/test 标签读取或源文件修改。

## 修订闭合记录

ABI 分工在正式 prepare 前修正了两项 artifact gate 与 staging 措辞，已直接核读 diff。最终 common.py SHA 为 `a16e1282c1747409203c6175a7a271df18e99ec6f90c9456a847842d2967591b`；data.py 为 `6f5c32a76aca28e1986ef79fd9808a7487dd8a4acd5b82acf8dd2331ee2b15d5`；fit.py 不变；phase.py 为 `0c8f7c11718db8ac06375ec466a2e2540521b1ecc0001a2d6f89556a8ff5bcc4`。

materialize 现在逐字段比对 selection 内的 feature receipt，复核 plan/cache SHA；预声明 head log location 容差 5e-4、概率容差 5e-5，另有逐项 metric 容差。非有限或超限写 qualified=false 后拒绝。data.py 增加 presence/mask 一致检查，组 latest 使用 max(start,end)。runtime generation 限定为正整数。

CPU qualification 的源码哈希与修订一致，明确仅为 2,499 参数 synthetic fixture。审阅指出的代码与文档缺口已闭合；实际三规模 artifact 是否通过仍待运行结果。后继时序 observability 是新合同资格，不阻断当前 T=1 prepare。
