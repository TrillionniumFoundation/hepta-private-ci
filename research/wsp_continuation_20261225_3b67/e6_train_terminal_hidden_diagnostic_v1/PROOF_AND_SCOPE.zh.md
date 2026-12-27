# 保存的 TRAIN 目标：固定终端解码与共享 147 维头的必要条件

状态：准备与静态审阅材料，尚未执行本目录的微型测试或真实缓存诊断。本目录不提出参数，不选择半径，不读取旧 TEST，不运行 Actor、神经网络、动态规划、PMF、优化器或原生 kernel。

## 1. 问题与来源边界

已完成的 `e6_saved_train_antichain_v1` 对同一批 128 个 TRAIN world 给出了七个独立的单 tick 抽象动作计划。其 1,386 个原 E6 正占用决策行中有 377 个改变目标：91 个 Q 目标（63 READ、28 WAIT）、279 个 Q→终端目标，以及 tick 6 的 7 个终端→其他终端目标。这些是本诊断固定输入，不据新分析更换、筛选或重排。

原完整图缓存的 `parent4.npy` 是实际四个头输出，`hidden49.npy` 是实际 `tanh` 隐层的 48 个 F64 字加一个精确的正 1 偏置坐标。原 `graph.actor_features` 对 `Actor.predict` 的四个输出字与另一次原头重建进行了逐字检查，再保存缓存与 `e6_actions`。本次从已核字节的原文件提取该来源，绝不把理想点积当成缓存来源。

本入口只打开 128 个原 NPZ 和 128 个已保存的 `local_choices` 文件。NPZ 中只解压 `parent4.npy`、`hidden49.npy`，其余五成员不解压、不解释。尤其不读取旧 teacher、目标残差、phi53、checkpoint 或 TEST。NPZ 全容器 SHA 仍按原输入索引核对；这需要哈希容器字节，不等于使用被封存成员的内容。两数组按物理节点索引；形式 exact-fee 轴只保留为行身份，不能覆盖原 Actor 的 F64 `state.charges`。

对同一 world 中多个原正占用 exact-fee 别名，要求物理节点、原动作、tick、合法 mask 一致；每个唯一正占用物理节点只做一次标量重放。所有正占用行的原动作都要由该重放重新匹配，再分析固定的 377 个改变目标。零占用别名、未来到达状态与全部保护约束不在这次几何诊断中重新构造。

## 2. 终端排序必须重放原标量程序

固定原源 `joint_deploy.py` 的相关运算为：

```python
def sigmoid(value):
    return 1/(1+np.exp(-np.clip(value, -700, 700)))

p = float(self.sigmoid(out[3]))
q = [0., *out[:3].tolist(), 1-2*p, 2*p-1]
```

这里 `p` 已转换成 Python `float`，所以最后两个终端得分是原 Python 浮点乘法与减法的结果，不能另用 NumPy 向量表达式、数学 sigmoid 或 logit 符号替换。极小非零 logit 仍可能被原程序舍入到 `p = 0.5`，三个终端都为零，低索引 STOP 胜出。logit 的符号不是机器程序的排序证明。

`scalar_decoder.py` 从固定 SHA 的原源 AST 提取原 `sigmoid`、原 `p` 赋值、原返回字典的 q/belief/logit 表达式，从 `graph.py` 提取原 `int(np.argmax(np.where(mask,prediction['q'],-np.inf)))` 表达式。未导入整个 Actor 或执行其 `predict`。唯一改变是用已存 `parent4` 代替已完成的神经网络前向，并省略不相关的返回字段。

每次返回须满足：六得分有限；Q 的三个字完全等于缓存前三字；p 在 [0,1]；全 mask 的原 NumPy argmax 与以这些实际字的精确有理值计算的最低索引 argmax 相等；终端子 mask 的 argmax 同样核对。得分、p、mask 和缓存行原字进入私有观测，不公开模型字节。

环境使用原 TRAIN 已记录的 Python 3.11.15、NumPy 2.3.5、NumPy 核心二进制 SHA、threadpoolctl 3.6.0 原源及其实际 threadpool 报告。六个线程环境变量须全为 1。以 `-I -S -B` 启动，显式加入原任务私有 site-packages；不运行 `.pth`、不安装、不导入 Torch。前后按原 `common.numeric_profile` 比较同一完整记录；解释器原二进制也核 SHA。

这仍是**原已记录 profile 上的标量重放**。它不是 NumPy 所有 Python 文件/系统数学库的全闭包证明，也不是 `exp`、BLAS 或新环境的普遍精化资格。旧缓存没有另存当时的 p 字，所以不能声称把新 p 字直接与历史 p 原件比较。原动作逐点复现是额外门，不能替代缺少的历史 p 字。本切片实际 BLAS/refinement 注册表保持空，不提供 caller 自授 profile 的入口。

## 3. 固定终端 winner 的必要性

设某点的三个固定终端动作在合法 mask 中的集合为 T，实际保存/重放的得分为 s。定义

\[
t_* = \min\operatorname*{argmax}_{t\in T} s_t.
\]

当原 posterior 输出字与上述标量解码固定时，只改变 WAIT/READ/REPAIR 三个 Q 分量，不能使任何其他终端动作成为最低索引总 argmax：胜出的终端必须先胜过全部合法终端。故目标终端 a≠t_* 是这种 Q-only 类的点态不可达见证，与范数半径无关；a=t_* 仅通过这一必要门，尚未同时压低全部 Q，更未验证共享参数或保护其他状态。

279 个 Q→终端目标全部照此检查，不根据符号猜测。7 个旧终端→其他终端目标也照此复核：若原总 winner 已为终端，它必为同一 t_*，因此不同终端目标应全部被此固定排序排除。若该来源一致性断言失败，整个诊断失败，不用它改选目标。

此点态结论绑定“posterior 原字与 decoder 固定”的接口。一个后续实际 147 头写回若不能保住该字/来源合同，必须另外审计，不能借此宣称任意未验证机器执行都已排除。

## 4. 以实际基线字为锚的理想 147 维模型

固定某行实际缓存隐藏向量 h∈Q^49，末坐标为 1。把 147 个自由度分成三个 49 维块 δ₁,δ₂,δ₃，依次表示 WAIT、READ、REPAIR 的 48 个 w2 坐标和 b2。这里没有读取或写入原权重；δ 只是尚未求解的理想实变量。

实际重放的六个基线得分字的精确有理值记为 s_a^0。**所分析的模型定义为**

\[
s_a^{ideal}(δ)=s_a^0+\langle h,δ_a\rangle\quad(a=1,2,3),
\qquad s_a^{ideal}(δ)=s_a^0\quad(a=0,4,5).
\]

这个定义精确保留 δ=0 的实际得分字值与动作。它没有把 `s_a^0` 换成原参数的精确实点积。后续实际 NumPy/BLAS 重新求值、保存增量舍入、参数写回与点积误差，需要 `e6_head_machine_enclosure_v1` 中的独立机器语义门；本诊断不导入或虚构任何已验证 actual-BLAS profile。理想必要范数界不是对所有真实舍入行为的无条件排除界。

## 5. 最低索引 tie 与完整目标半空间

对固定 Q 目标 a 和每个其他合法动作 b，令

\[
v_{ab}=e_a\otimes h-\mathbf1_{b\in\{1,2,3\}}e_b\otimes h,
\qquad r_{ab}=s_b^0-s_a^0.
\]

其中 e_a 指三块中的 a−1 块。则 a 被选中的充分必要的点态理想条件是

\[
\langle v_{ab},δ\rangle>r_{ab}\quad(b<a),\qquad
\langle v_{ab},δ\rangle\ge r_{ab}\quad(b>a).
\]

低索引竞争者必须严格击败，高索引竞争者可以平分。不能给所有边统一弱不等式。合法 mask 全部保留；每个固定 Q 目标最多五边。91 个目标全部生成，最多 455 条边。不设置 margin reserve、不引入候选半径或目标重加权。

系数采用无损分块存储：private feature bank 保存 h49 原字，边保存其 feature_ref、目标块 +1、Q 竞争块 −1、RHS 的精确分数、strict。由于两块互不重叠，单 Q 块边的 ||v||²=||h||²，双 Q 块边为 2||h||²。偏置为 1 保证这些 Q 目标边的范数严格正。

## 6. 每条边的必要半径平方与严格下确界

对 v≠0，Cauchy–Schwarz 给出满足一条边所需的最小范数平方下确界

\[
L=\frac{\max(r,0)^2}{\|v\|^2}.
\]

弱边 `v·δ≥r` 在 δ=max(r,0)v/||v||² 取到 L；严格边且 r<0 时 δ=0 已可行，L=0 且取到；严格边且 r≥0 时不取到 L，必须 `R²>L`。特别是严格零 gap 仍要求正半径，不能把 L=0 当作零修改可行。

若 v=0，弱边可行当且仅当 r≤0，严格边可行当且仅当 r<0；否则是与半径无关的不可能条件。这条分支纳入合成资格，虽然实际 Q 目标有偏置 1 而不会触发它。

每个 tick 报告所有边的 max L，且若达到最大值的任一边是严格且不取到，标 `R²>max L`。这是整个固定目标集合的一项必要条件，**不是**其共同最小范数、可行解、量化解或实际 F64 写回可行性。也不继承旧 159 实验的 R 或 0.5% 预算。所有 `radius_chosen`、`decision` 为 null。

## 7. 共享隐藏表示的别名边界

在同一个单 tick 计划内，对 377 个改变目标按 h49 的精确值分组；F64 的 ±0 在有理值意义相同，故另存字节相等标志，不能混淆两者。对同隐藏组再按六个实际基线得分值和合法 mask 分组。

若 h、六个实际锚和合法 mask 全相同，则任意共享 δ 产生相同理想得分与同一最低索引动作。同组要求两个不同目标就是点态共同不可达见证。若只有 h 相同、实际锚或 mask 不同，则不能仅凭 hidden alias 判不可达；它仍可产生不同动作，输出只记录该事实。

这些组只包含已固定的正占用**改变目标**。不加入其余基线保护行，也不把单 tick 计划外或零占用 formal-fee 别名混在一起。无别名矛盾也不证明可实现。完整 shared147 要同时加入全部保护、前缀、可能新增后继与机器边界，仍是后续独立问题。

## 8. 资格、失败与成本口径

微型资格有 12 个方法、57 次显式被计数 API 调用（27 返回、30 预期拒绝）；内部有限字解码、分数操作和 AST 构造没有伪装成该顶层 API 次数。它运行 8 次原 scalar sigmoid、8 次全 mask argmax、8 次终端 argmax，0 模型/矩阵乘法。正负零、最小 subnormal、±700/±1000 clip、严格/弱 tie、单/双块范数、零法向、恶意类型/extent、NPZ 只解两成员、源 pin 与 alias 边界均固定在源内。

真实缓存诊断须另批，并依赖相同冻结的微型成功结果及原 job 的可信 succeeded/exit0/durable/complete 终态。最多 1,386 个唯一正占用物理节点，各一 scalar sigmoid、两次 argmax；确切去重数运行后报告，不预报为 1,386 次。读取 128 个 NPZ 与 128 个 saved choices，前后分别核字节；成功为 256 次完成的 NPZ 原字读取（128 before+128 after），仅 before 的 256 个 NPY 成员解压。若前门失败，attempt 与 completed-return 分开保留，不能写成没有读过数据。

任何 source、环境、mask、缓存动作、目标计数、资源或 after 门失败均为 `NOT_COMPLETED`。原 key 未知只查原 job；不换 key、换版本、换 profile、增预算或删例自动再跑。没有模型 REJECT/ACCEPT，没有生产、写权重或 rollback 授权。source/protocol/输入来源均前后核；输出包含所有七 tick，不选最好的一层。public projection 以后另作，原 feature、parent、belief、logits 与私有路径均留私有证据。

## 9. 可追溯源

固定原件与字节身份见 `REFERENCE_ORIGINS.private.json`、`FREEZE.json`。核心原源：`reference/joint_deploy.py` SHA c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26；`reference/graph.py` SHA 1c47ce09de5d42defbccdd59cf64e0d84d78b952bfaddef539a07ffb0134d12d；`reference/common.py` SHA bcf5c98fd4079891ceb725d90b3f6c4a8e910c0e9b9d5c097c9e5aa41d708d6a。原 TRAIN numeric-profile/result 与 antichain/result/manifest 也作为完整固定输入，不调用历史模型重建来源。
