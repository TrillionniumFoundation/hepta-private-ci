# 原生产器前缀与实际数值 profile：固定两旧图资格

## 1. 此次唯一计算

使用已经消费的 IID_003、OOD_006，按此顺序重新执行原图的生产部分及 X85。原两图共有 573 个状态、596 条 continuation 边、48,705 个 X85 存储字、142 个按原规则去重的物理表示 key。所有标签、状态顺序、边顺序、概率、费用、后验、终止收益以及输入字均与原件比较。不会生成随机数、抽新 seed、选择另两图、运行隐藏层/读出、策略或最优价值 DP、优化器、参数修改。

这是一项有边界的新数值资格工作，成本单列。它不会被计作 19 头旧图核验的重复计算，也不把原概率重放的 Python 3.12.16 身份继承给这里的 Python 3.14.4。若有任一不同，保留两张预定图的所有完整输出，状态为 `COMPLETE_DIFFERENCES_QUALIFICATION_FALSE`；不放宽逐字门、不重选后端、日程、子集或容差。完成的阴性资格可有完整成本，但 `qualified` 必须为 false，不能用于开启 fresh 观察。

## 2. 原 source 与 artifact 身份

原 13 份源均从已持久原完整包恢复，以原 `SOURCES.json` SHA `3e6b151f79d9517566a9ac6b6095804c8cabbf4ff8e08cc1d7840937bb8d29f6` 的每文件大小/SHA 验证。只 AST 装配原定义，不执行训练、旧实验、随机或内容 owner 入口。

实际调用闭包是 `checked_replay.checked_mm/MM`、`legacy_task.public_features`、`joint_task` 的 initial/legal/due/successor/public_features 与完整 Oracle 类的概率方法、`joint_deploy` 的 prior_mass/NumpyPolicy.represent、`planning.OwnTableLaw`、`run_head_edit.outcomes` 和 `value_graph` 的 build 前缀/semantic_inputs。其余原源作为源身份保留，不声称被数值执行。

原 cce6 完整 JSON 为 384,628 B，SHA `cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b`。各输入 graph、X、完整 BINDINGS/MEMBER_SHA256 保留；BINDINGS 的原模型 SHA、完整 graph SHA、X 的 dtype/shape/SHA 与固定输入相接。完整 source/inputs 清单在协议内固定，执行前后均复核。

## 3. 删除最优 DP 为何不改变 producer

原 `value_graph.build` 顶层函数体固定为 19 个 statement：

1. 前 15 个 statement 已完成 DFS 枚举、keys/states/indices/order、合法 mask、posterior、terminal、完整 edges 和 normalization_error，并完成原概率门。
2. 第 16 个 statement 新分配 `qstar=terminal.copy()` 与 `optimal=np.zeros(...)`；不产生 terminal 别名。
3. 第 17 个只增加 `WORK['own_optimal_DPs']`。
4. 第 18 个反向 DP 只写新 qstar/optimal 以及 index/offset/outgoing/total/probability/after/fee 等局部变量，没有修改原 states、keys、masks、terminal、edges、order、public，也不调用额外概率或表示方法。
5. 最后 return 构造字典。删去其中 `qstar` 与 `optimal_values` 两项之后，任何剩余表达式都不依赖上述 DP 数组或循环局部变量。

新编译器要求原 AST 的 body 长度、完整三 statement 后缀及 14 个 return keyword 精确吻合。只深拷贝前 15 个原 AST statement，再深拷贝原 return，删除两个约定字段；其他原 AST 必须完全相同。编译收据保存原前缀 AST SHA、最终函数 AST SHA、保留字段和被移除字段。完整原源 SHA 又独立限定具体版本。

因此对任意相同 public/base/profile、只要原生产前缀完成，新程序与原程序在进入 DP 之前完全相同；原 DP 不能改变被保留的结果。本次旧图检查还将对这些结果的所有字段进行实际逐字比较。**没有**调用原 DP 来“验证没有 DP”。

完整 Oracle 类的 `q/_uncached_value` 以及 NumpyPolicy 的 `predict/linear/sigmoid` 都替换为计数后抛错的 tripwire。原 `_value` cache 必须始终为空；原最优 DP counter 必须为零。`strict_hidden/strict_scores/evaluate` 不装配。两图各构造一个概率 Oracle 和一个 table policy；另有一个跨两图共用的表示 policy。三个 Python 对象构造不等于神经 forward。

## 4. 原数值顺序保持

`MM` 只按原 transformer 把 `@` 替换为原 `checked_mm`。四种原参考路径是逐项乘积后 `np.sum`，或 `np.einsum(..., optimize=False)`；`np.matmul` 的结果只用于原 finite/差值审计。函数仍返回原 ref。包装器只记录调用数、形状和参与参考的标量乘积数，不代换任何数值。所有调用必须完成其原 matmul audit。

semantic_inputs 的缓存仍只由 tick 与原 observation_tick/observation/reliability 历史组成；状态敏感的 public43（包括 charges）每行重新计算。拼接顺序保持 `public43,mass33,bank9`。原 F64 概率/费用不重新归一，不把显示十进制或物理 CTMC 理想数值替代它。

输入 cap 固定 1317，来自已经独立审过的原全 law 展开树上界，包含 delay2 pending 节点与 budget0 的 repair 分支。每一图必须完整枚举；cap/预算/任意算术失败保留为失败，不能截短后称资格。X85 的有限性与 |X|≤2 是当前已证明生产域的观察检查，不从新样本最大值选择边界。

## 5. 实际 Python/NumPy 身份

使用已知 AI395 独立 venv：`/home/qq/.local/state/hepta-compute/wsp-20a6-fit11-fresh128/venv/bin/python`，Py3.14.4、NumPy2.3.5。此前仅执行一次 stdlib 元数据读取，0 NumPy import/0 模型载入/0 图：完整 CPU .058464 秒，wall .104751551 秒；原始 job/source/receipt 均保留。

该 metadata 绑定实际 Python 二进制、pyvenv.cfg、METADATA/WHEEL/RECORD、einsumfunc.py 和六个 NumPy extension 的完整大小与 SHA。新子进程首先验证这些文件，再依照已固定 RECORD 逐项核查全部带 SHA256 的安装文件（包括包内 Python/C 扩展及附带库）；每项都限制在已知 venv 内。RECORD 本体单独已 pin，未带 hash 的 pyc 不作为身份依据。

子进程用 `-I -B -X pycache_prefix=<本次新输出下不存在的目录>`，不读取旧缓存 pyc，也不创建新 pyc。环境线程固定 1，CPU affinity 选原当前允许集合中的最小一个，保存实际 core id/CPU features/NumPy add-multiply-divide dispatch。NumPy 导入后检查 FE_TONEAREST、gradual underflow、一个 halfway ties-to-even 和一个 0.75 ULP 的 nearest-rounding 探针；完成后再次记录同一 profile、重新验证全部安装文件。两个固定 probe 轮共六组，不把它们计成神经调用。

此 profile 的原参考算术与 NumPy2.3.5 官方源的正项 F64 reduction 结构已有独立静态审查，完整来源补充与原支持定理一并绑定。两图匹配证明**这些旧输入**的跨 profile 对应，不能单凭有限数据推出任意输入的 NumPy/其他后端逐字等价；也不是全二进制形式化验证。

后续 fresh 的潜在目标将显式定义为同一固定原生产参考 profile 加固定 Rust 算术政策，完成结果必须与该定义绑定。任意技术或观察门失败返回完整参数域/不作推断；不为取得 CI 给失败 seed 赋零或补抽。原 Fresh18 v2 的 CI=false 不被本次资格修改。

## 6. 比较与完整保留

去掉原两个 DP 专用字段后，对 graph 的所有 dict/list/type/scalar 递归检查。每个 float 比较完整 little-endian 64-bit 字，包括 signed zero；所有节点/边/原顺序都保留。X85 比较完整字数组，给总不同词数、最大绝对差/ULP 和前 16 个定位；完整新数组始终保存，所以展示截断不删除证据。

每图保存 graph prefix、X85、posterior、terminal、全部 edge probability/fee 数组及其校验结果。还保存安装分发清单、实际 profile、完整原调用计数、AST 前缀证书、两图结果与子进程成本。若差异存在，仍报告预定两图所有结果；无结果驱动择优。

## 7. 执行器与费用边界

复用已经完整审过且实际执行过的原 owner helper `99bb1bd5…`，仅调用普通文件 pin、own-child/subreaper、waited CPU、归档函数，不调用其 main/build/registry。执行恰一个科学子进程。实际 Linux own-child 接口必须存在且初始无子进程，之后才建立本任务隔离；失败前未建立隔离不信号已有 child。正常退出若仍有本任务后代，清理后仍永久失败。

预算为科学 phase（等待回收的 child 加 phase owner）10 CPU 秒、20 wall 秒；科学程序自身完整接受上限同为10/20，cooperative guard9.5/19，RLIMIT_CPU11/12只作超时后的硬止损。完整 owner 的15 CPU/30 wall 接受门在所有大输出 hash、归档 fsync 和全成员读回后判定；入口35秒 watchdog不是接受预算，cleanup是独立最多5秒止损。全部实际超限仍记录，不追认为门内。

目标根必须在原 AI395 dev66306，实际空闲≥2GiB，先分配并 fsync/readback1MiB SHAKE不可稀疏 reserve。只使用新独立 study/output 路径，不改原任何模型/数据/owner。仅最后小型结果/成本收据、读回、stdout与退出显式位于接受快照之后。科学子进程也只在自己的 mkdir 成功之后写失败收据；输出路径已存在或 mkdir 失败时只向 stdout 报告，不能向原目录写入。归档/收据失败不能报 COMPLETE。正常完成但数值有差异时 owner 的 `complete` 可以为真，`qualified` 必须为假。

本次既不提交 Colab/Kaggle，也不重试原 UNKNOWN/403任务。旧云失败、旧 build/checker失败、未知恢复成本与旧训练成本保留原记录；不会被新小资格的费用覆盖。
