# Direct preference conditioning：134 参数设计 V1

状态：仅设计，等待 root 审阅后写实现；未导入候选、未做模型计算、差分或训练。原 131 参数程序及其 876 比较资格保持封存。本增量只补初始偏好对路由的直接条件化，不称“完整状态策略”、自然多模态系统或一般递归目标已经实现。

## 1. 要补的确切缺口

原 actor 为 `ell=W f(x,s0)+b`，`f∈R6` 在首次路由前由输入与物理初态产生，不直接读取 `u0`。固定 x、物理初态和参数，把 u0 从 −c 改为 +c，不改变此 actor 的概率；但后续形成控制、物理反馈和终端偏好仍会改变各路线收益。这是路由表示上的别名，不代表两种初始偏好的全模型输出相同。

增加唯一参数 `actor.preference=v∈R3`，规定

\[
\ell_i=W_i f+b_i+v_i u_0,\qquad p_i=\operatorname{softmax}(\ell)_i.
\]

因此共有 134 个标量。固定同一 f，精确实数下

\[
\log[p_i(+c)/p_j(+c)]-\log[p_i(-c)/p_j(-c)]=2c(v_i-v_j).
\]

c 非零且 v 非常数时至少一个 log-odds 改变；这不保证 J 或固定外部质量提高。给所有 v_i 同加常数只产生共同 logit 平移，精确概率不变，因此三参数存在一维规范自由度。资格检查该不变性；本版不通过强制投影悄悄改成两参数。

## 2. 拟采用的最小实现边界

新建 `preference_portfolio.py`，子类沿用固定 `AffineFormationPortfolio`，不改三份形成模块和五份 HCSN / 旧桥源码。默认 v 为全零；数值资格显式设非零 v。原 131 参数形状和名称全部保留。

前向采用一次显式输入参数映射 `b_eff=b+v*u0`，再调用原 `forward` 一次。它仅改变 actor.bias 的调用副本：body、formation、readout 参数及输入、物理初态不变；不 monkeypatch、不修改 supplied 数组、不执行第二次 body 或 softmax。原 forward 在每次调用中仍只执行一个 actor、三次 body、五个形成决策（启用时）。

**binary64 运算合同**固定为 `W@f + (b + v*u0)`；它在实数上等于上式，但不声称与 `(W@f+b)+v*u0` 在所有浮点输入上逐位一致。v 全零时直接沿用原 b 的字节，不先执行 `b+0`，避免改变负零。该分支不关闭新参数的数学导数。

原 forward 返回不可变 trace 后，仅用 `dataclasses.replace` 生成新 trace：parameters 指回经校验、未折叠的原 134 参数快照；probability 保持原 forward 按 b_eff 实际算出的值；work 增加折叠偏置、`v*u0`、是否走零 v 直通和数值求值顺序等可审字段。其它 route tapes、状态、费用及输出复用同一只读对象。原 owner/configuration 检查保留，子类有独立 profile 名。

参数映射增加三次乘法、三次加法和副本 / 身份检查工作；全零直通省去该乘加。这些是显式实现开销，不计成原固定物理费用率，也不声称是免费操作。研究枚举的三 body 次数仍不等于一次实际部署路线费用。

finite u0（拒绝 bool）、v 的形状 / 有限值、折叠偏置有限、原 logits / probability 域检查均保留。溢出或概率小于原 `1e-12` 下限时失败，不做 clipping、floor 或换参数重试。

## 3. VJP：只补两条精确链

沿用原 affine 目标 `J=Σ p_i R_i`，没有终端 CE、风险 tilt 或新 critic。记

\[
\bar\ell_i=p_i(R_i-J).
\]

原 `reverse_affine` 用新 trace 中的实际 p 反传全部旧链；它不读取 actor.bias 的数值，故恢复原参数快照不改变既有链式结果。所有 body、formation、readout、输入、共享物理初态及形成费用 cotangent 均由原反向程序计算。随后只增加

\[
\nabla_v J=u_0\bar\ell,\qquad
\bar u_0\leftarrow\bar u_0+v^\top\bar\ell.
\]

新代码必须在补项后重新做有限值检查。不得把 `v^T logits_bar` 误当成 formation 链、不得漏加到已有 u0 导数、不得把参数 v 的梯度重复送入 body。返回新字典及明确的 `direct_preference_cotangent`，不修改旧 trace / 上游结果对象。

## 4. 零 v 退化面

任意合法原参数、x、u0 下，v=0 时前向值与原 131 参数目标相同；原 131 个参数、输入、初态与 u0 的导数也相同。**新增 v 导数一般不是零**：它仍等于 `u0*logits_bar`。这使从 v=0 的配对初始化可以学习直接条件化，不能把零 v 直通写成 stop-gradient。

与更旧的 beta=0 桥接退化仍需同时满足关闭形成、u0=0、delta=0；本增量不重新声称仅 v=0 就回到那个不同合同。资格用已保存的 131 原件作零 v 对照，不另跑旧 876 资格。

## 5. 可声称与仍未闭合的范围

该策略直接读取六维 feature 与一个初始偏好标量，仍没有把完整物理状态、预算、历史或其它模态作为独立 actor 输入。共同 T=2、commit 后冻结输出 / u、两段顺序反馈、固定 utility rate 与原 affine 目标保持。131 资格只支持复用其已核部分；新增路由和两条 VJP 必须取得新资格实际退出后才能称已验证。生产 evaluator、真实 HIA 采用、全费用事件账本和一般非线性 driver 不属于本次增量。
