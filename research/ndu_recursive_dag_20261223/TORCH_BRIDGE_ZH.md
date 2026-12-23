# 递归 NDU 的最小 Torch 一阶桥

本目录新增 `ndu_torch.py` 和 `check_ndu_torch.py`。数值算法仍是已发布
`recursive_ndu.py`，本桥不复制 CE、softmax、稳定展开或 DAG 反传公式。
当前状态是源码候选；两项新连接检查尚未执行。

## 接口与固定顺序

```python
import torch
import recursive_ndu as ndu
from ndu_torch import Layout, value

nodes = (ndu.Node("root", 0.0, 1.0, 0.4, (
    ndu.Action("a", 0.0, (
        ndu.Edge(None, 0.1), ndu.Edge(None, 0.3))),
)),)
layout = Layout(nodes, "root")
constants = [torch.tensor(x, dtype=torch.float64) for x in layout.initial]
# model_reward 是上游模型生成的 CPU/F64 标量，可保留自己的计算图。
constants[layout.index("root", "r", 0, 0)] = model_reward
parameters = torch.stack(constants)
objective = value(layout, parameters)
objective.backward()
```

`Layout` 固定节点、动作和有向边。节点按 key 的字典序排列，动作与边沿用
原模板顺序。每个节点先放 `c, gamma, kappa`；随后每个动作放一个
`policy_logits`，再逐边放 `r, beta, kernel_logits`。每一位置都是
`Slot(node, field, action_index, edge_index)`，可通过 `layout.slots` 查阅，
或通过 `layout.index(...)` 获取位置。没有根据数值重排或删除支持。

参数必须是一维、精确长度、有限、strided CPU `torch.float64` 张量。
返回值为零维 CPU/F64 张量。桥不会默默改变 dtype 或设备；如上游参数为
F32，调用者可显式使用原生 Torch cast，把其 AD 语义留在外层计算图中。

拓扑构造只调用原后端的 `_prepare` 作模板准入，不计算 CE。实际 forward
把当前张量值转换为独立 Python floats，按固定拓扑重建原 Node/Action/Edge，
调用原 `forward` 一次，并保存那次真实 Tape。backward 调用原
`pullback(Tape, cotangent)`，按完全相同的 slot 顺序返回一维 cotangent。
没有 backward 中的重新 forward，也没有用另一个近似目标替换原目标。

## 数学与数值域

目标仍为

\[
V_s=c_s+\gamma_s\operatorname{CE}_{\kappa_s}
\bigl(r_e+\beta_eV_{\mathrm{child}(e)}\bigr),\qquad
p_e=\pi(a\mid s)K(e\mid s,a).
\]

继承原后端的全部域限制：至多 128 节点、4096 边；标量 c、r 及实际 X、V
绝对值不超过 10^6；gamma、beta 在 [0,8]；每个 policy/kernel logit
绝对值不超过 16；kappa 为 0 或 [2^-20,64]；每节点 kappa 乘实际 payoff
跨度不超过 128。实际物理概率保持正的可表示支持。根 cotangent 绝对值不
超过 10^6，原 pullback 中出现非有限值仍拒绝。本桥没有扩大到“所有有限浮点”
输入，也没有在超域时 clip、fallback 或换算法。

梯度是既定实数 CE 族的一阶导数经过原数值后端的实现，不是对所有 IEEE
舍入分支组成的离散程序作字面导数。特别是 kappa=0 时返回既定族的右导数
`-Var_p(X)/2`。它不表示可以跨越原不支持的 (0,2^-20) 区间做有限差分。
本桥没有二阶、forward AD/JVP、vmap、CUDA 或编译内核支持。

## 固定偏好与可训练参数的分工

返回 kappa 的敏感度是为了诊断或外部校准，不把它自动加入模型最大化目标。
对于 kappa>0，令 `w ∝ p exp(-kappa X)`，则

\[
\frac{\partial\operatorname{CE}_\kappa}{\partial\kappa}
=\frac{\mathbb E_wX-\operatorname{CE}_\kappa}{\kappa}
=-\frac{D_{\mathrm{KL}}(w\|p)}{\kappa^2}\leq0.
\]

gamma、beta 非负时，原 DAG root 对每个节点 value 的 adjoint 非负。
因此让风险厌恶也自由参与同一个最大化目标，一般会将它推向下界。
模型参数、奖励代理和固定支持上的 logits 可以连接到模型计算图；
偏好 kappa 应固定、外部校准或由独立目标决定。示例默认全部模板值是常量，
只明确替换需要训练的 reward；没有 optimizer 或自动参数选择。

终端边的 beta 在 layout 中仍有明确 slot，但必须为常量零；原 forward
拒绝非零值，返回的结构性 cotangent 为零。这是固定终端结构上的约定，
不是允许改变终端定义后仍声称该方向导数为零。

## 两种共享语义

原后端对所有通向同一 child 的 cotangent 求和，本桥直接继承这个 DAG
语义。另一个层面是同一个 Torch 模型张量出现在多个 scalar slot：
调用者用 `torch.stack` 构造向量，Torch 将对应 slot 的 cotangent
累计回同一个上游张量。本桥不通过 Python 浮点重建上游计算图。

保存输入张量供 `ctx.saved_tensors` 读取，backward 会触发 Torch 原生
version 检查；forward Tape 的 Python 标量也不与输入储存共享。
`once_differentiable` 明确限定一阶使用。普通 frozen dataclass 和原生
version 机制不是对恶意修改内部对象或绕过 Torch 版本计数的防护承诺。

## 只设计两项新的连接检查

入口为 `check_ndu_torch.run_checks(engine, emit)`。engine 是已准入的
完整 16 状态 `CarryReference`；emit 必须保留完整记录。没有新增命令行
外控或多层资格框架。原 6 项 DAG、3 项 carry Torch、16 项 carry NumPy
检查均不被调用。

1. 混合三节点 DAG：比较原后端与 Torch 的 value 和每个 scalar slot
   cotangent，包含 kappa=0、终端 beta=0、三个流入共享 child 的边。
   再将同一 Torch 标量放入两个 slot，核原生 alias 累加与被替换位置的
   零梯度。这里取全部参数敏感度不构成偏好参数优化。
2. 两次完整 carry：两批次、每批次全部 16 状态、两个固定 held input，
   两次调用共享同一组 28 body 参数。中间与最终状态分别经固定 dyadic
   权重线性投影得到两个可微代理奖励 r0、r1，再进入两层递归 NDU：
   tail = -0.01 + 0.9 CE_0.4(r1, 0.08)，root = 0.02 +
   1.1 CE_0.65(r0 + 0.8 tail, 0.03)。tail 的两个 conditional logits
   固定为 (0.1,-0.15)，root 的两个 policy logits 固定为 (0.15,-0.1)。
   各自其余单元素支持概率为 1。0.65×0.8×0.9 不等于 0.4，故这项连接
   明确经过不匹配风险时钟的真实跨层递归，没有用单个终端 CE 替代。
   参考路径使用原 CarryReference 的两次 forward/pullback，先用 NDU 奖励 cotangent
   形成第二步 terminal，再将其初态 cotangent 与第一步直接代理奖励的
   cotangent 相加。核初态、两 held input、全部共享 body 梯度和 NDU slots。

两项比较事前采用 `atol=2e-12, rtol=2e-11`，比较记录含完整输入、
actual/reference 值、Tape、各层 pullback、梯度和每项比较标志。比较条件
失败时，先 emit 本项记录再抛异常；正常输出为两项记录和一份 summary。
本检查函数不捕获 backend 或其他意外异常。若异常发生在本项 emit 之前，
该项尚未形成完整记录，实际 ENTRY 必须保留完整 traceback、真实非零退出和
此前已 emit 的全部记录，不能把 RAM 中未写出的值称为已保全的失败原件。

这两项不是原 backend 全准入域、Torch version 或高阶拒绝行为的运行资格；
上述边界只有来源及实现审阅支持，不冒充本两项已经逐一测试。它们是一阶
接线检查，不是新有限差分研究、训练加速测量或泛化实验。第二项的代理奖励是明确的人工线性状态函数，不能将它称作
真实文字、音频、图像或视频 codec/任务质量已可微。固定拓扑也不能把离散
支持变化、输出解码或 hidden-target 推断自动变成可微对象。

## 来源绑定

原后端 `recursive_ndu.py`：10204 B，
SHA256 `2a1e2512fa221dee16bd86cd5643b5dd76685830f62dfbc1a0437edc054e5606`。
原后端、其六项首次检查源码和 carry Torch 已发布于
`6afe18a573d9441f52302c67b4af50aa99ddd4d6`。

carry Torch 原闭包为
`a45c325e83ce5a519899af52d9fa4222be76d8cef9b908e7fc811a7d3f9daa55`，
其原物理父闭包为
`9a302b0e61e9a2687befdc751c6304051c3daae72b3350a7a694a31044b16a97`。
本检查只复用已固定 `check_carry_torch.fixture` 与 `check_carry.pack`
作为样本构造和完整记录编码，不调用它们的旧 run_checks。实际新执行之前
仍需把这三份新文件、原 backend 和上述 carry/source-loader/reference
依赖一起逐字绑定；本说明不是声称新两项已经运行或已经通过。
