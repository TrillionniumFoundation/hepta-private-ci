# Decoder cache 配对资格协议（执行前）

## 固定科学问题

验证原 21 路径枚举与 cache 的前向、path law、完整参数 VJP、公共输入
VJP 是否相同，并用真实 Linear hooks 检查工作量。不是训练效果实验。
不读取 C7FA 私有特征，不训练、不更新参数、不筛选 seed，不应用末层 fold。

原 body 及 affine/config 三个依赖必须取 natural C7FA V3 的原字；
新增 cache.py、support.py、qualify.py 为单独版本，原 body 不打补丁。
模型为 D768/W12，126118 参数、29 张量，B8 混合观测模态。
fixture 为源码指定的确定性模运算张量；target 为固定的独立 assessor
输入，不对 target 求导。模型输入中未观测模态的导数应为零。

## 六个固定配对

2 seeds (2801,2802) × 3 objectives (NDU、RN、fixed_mu)。每个 seed
构造 original/cache 两份模型，初始参数按原字相同，随后三种目标重复
使用这些参数且不更新。每次目标重新前向，清空旧梯度，做一次 backward。
每个 pair 的 original 总在 cache 前执行；不把这种固定次序的时间当作
经过预热、随机交叉排序的性能基准。

- 4 次初始化，12 F、12 B，0 update。
- 所有 21 条路径、5 个 actor、20 个 joint-state rate 更新保留。
- 原 B8 每 F 118 Linear、12909608 weight MAC、521000 bias add。
- cache 每 F 58 Linear、4062248 weight MAC、152360 bias add。
- 合计 1056 Linear、101831136 forward weight MAC、4040160 bias add。
- backward matrix reserve 203662272，只是按前向实际 MAC ×2 记账，
  不等于测量完整 backward FLOPs，也不声称 native 200M episode。

## 预声明验收

每个 pair 分别比较全部预测、path log probability、5 个 actor logits、
目标标量、模型输入梯度及全部同名参数梯度，逐元素对称界为
abs(left-right) ≤ 2e-12 + 2e-11 max(abs(left),abs(right))。
不使用只看 loss、梯度范数或少数坐标的替代检查。
actor logits 和 path law 额外要求 bitwise 相同。
NDU/RN 的 29 个参数梯度必须 present；fixed_mu 的 actor.weight、
actor.bias 应恰好 None，其余 27 个 present。数值零允许存在。
所有初始/最终参数 pins 相同，所有原源码执行前后 pins 相同。

第一次失败立即保留当前 case/pass/计数和 traceback，不改变容差、预算、
seed、目标或源码后再把新执行记作原执行；不自动重试。
nonfinite 比较记录显式失败和原 tensor pin，JSON 字段使用 null 表示
没有有限的最大误差，避免 NaN 序列化覆盖原始失败。

## 资源与运行时

使用已核验 ROG Torch2.9.1+cpu 环境，单线程、deterministic algorithms。
用户优先的 Colab/Kaggle readiness 已单独保留；本小型 CPU 资格不采用
不属于本任务的既有云 runtime，也不改变云资源上限或身份绑定。
科学 entry 120 秒绝对 deadline，起点在 Torch import 前；H outer 需另有
部署/完整结果保存余量，并在单个 CPU100%/2GiB H job 中运行一次。
tensor hash bytes 上限128MiB，comparison cells 上限8Mi，RESULT 上限2MiB。
这些额外 hash、比较、stack、fixture、非线性费用未计入 Linear MAC，
不能将 Linear 下降比例解释为全部计算或 wall-time 同比例下降。

保存六组全部误差与 passes、实际 hooks、初始 pins、首错及 source/runtime
前后身份；同时保留完整 H status/stdout/stderr。H0 只在域检查通过、
结果完整持久且原件已取回后登记。计划4init/12F/12B此时均未执行。

## 关联证明与限制

PROOF_ZH.md 的数学命题适用于纯局部 decoder；它不把有限数值检查
升级为所有硬件和全部非光滑点的形式化浮点等价。
同参数下 NDU 应保持不变，因而此实验不要求正收益。
整个改进只减少训练枚举里的重复 readout；原 causal run() 没有改动。
