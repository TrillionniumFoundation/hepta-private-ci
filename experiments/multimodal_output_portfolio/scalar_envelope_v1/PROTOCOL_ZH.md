# 七参数 envelope 与 Torch value VJP：独立紧凑资格协议 v1

状态：SOURCE_ONLY。该协议不修改已有 80-case forward qualifier，不重放旧 H；Root 采用确切 freeze 后，按已授权的 ROG 现有 Torch 环境单次派发。源阶段只做文本/身份/AST，未 import Torch、候选或参考入口。

## 1. 精确对象和实现

逐字复用已采用 scalar_control.py：11850 B / SHA256 1275ec18a835694e23a1108ae8acc595fad50be01bc327fb7f4b4f0ce3884d34 / Git blob a59274ac959d18b63229b4a6a2065436dac16f27。40 次早期二分、H 根容差 4e-14，原 Profile 与完整风险目标不变。

参数顺序为 budget B、deadline_probability δ、dt Δ、discount ρ、utility_curvature λ、risk_weight β、service_cost c。

envelope.py 是 stdlib evaluator。每次调用一次已采用 solver，在得到的同一 profile/u/v 上计算七个参数 partial；两个 H、B 的归一化曲线及价格、law δ、clock Δ 和风险 β 全部进入公式。梯度对应观测近似 argmax，formal_envelope_gradient_certificate 始终 False。

torch_value.py 提供 CPU float64 的 optimal_value，接受非空 (...,7)，返回 (...)。每行分别构造自己的 Profile、自己的两层 H 和 driver，没有沿用首行 self.p。backward 乘非零上游 cotangent，返回输入同形状的七参数梯度；共享上游参数由正常 autograd 累加。只支持一阶 VJP，明确 once_differentiable；不输出 controls，不声称 double backward、vmap 或 compile 资格。

## 2. 固定五个 profile 与差分

四个直接 profile：

| 名称 | B | δ | Δ | ρ | λ | β | c |
|---|---:|---:|---:|---:|---:|---:|---:|
| nominal | 1 | .35 | .5 | .4 | .15 | .3 | .15 |
| different_driver | 1.5 | .6 | .25 | .7 | .05 | .2 | .2 |
| left_boundary | 1.75 | .45 | .75 | .6 | .1 | .1 | .9 |
| zero_cost | .8 | .55 | .4 | .5 | .1 | .15 | 0 |

第五个是预定解析构造的真实最优 carry 接缝，不作搜索：B=1、Δ=.5、ρ=.4、λ=β=0，u0=1/32、v0=7/8、s0=29/32；令 d=M(s0)、D'=2g'(u0)(1−4g(u0))、C'=d−6g(u0)g'(u0)、a=1.2，取 δ=(4d−C'/a)/(D'−C'/a)，c=d。它让 R_*'(u0)=0 且 late 边际为零；严格凹性给唯一最优在该接缝。公式和所有常数预先固定，未来浮点构造结果及 hex words 存入 PLAN；若越域直接失败，不另选点。

left_boundary 有 4d=6.3>M(0)，而 R_*'(0)≤M(0)−4d<0，因此检查 u*=0。zero_cost 的早期最优是内点。原 no-late 内部接缝不作为“应当最优”案例：在 v=0 且 d=M(u)>0 时 C'=D'≤d，正权重及 H'>1 给 R_*'<0。

每个五 profile 均做七参数重优化 value FD，共 35 个方向。固定 h=2^-16。一般用中心 ±h；zero_cost 的 c，以及接缝的 λ/β，从 0 用二阶前向 [-3V(0)+4V(h)−V(2h)]/(2h)。总计 70 个扰动 solve，绝不越过原 guard。

接缝另检查价格 −h 的最优 late 为 carry_binding、+h 为 target_interior。其两侧 du/dd<0，而 carry 接缝位置 (1−s_d)/3 随 d 增加，所以所查方向是预定可达切换。

差分门预声明为 abs(error)≤2e-7+2e-6*abs(expected)。没有根据结果调整步长、容差或菜单。位置门为 2e-8。这些均是 F64 资格，不是区间证书。

## 3. Torch batch、标量及共享 encoder 链

一次五行非连续 batch 输入，五行 driver 不同；上游 cotangent 为 [-1.25,.5,2,-.75,1.5]。对照五个 stdlib baseline 的 value 与七坐标 VJP。另一次标量 profile 验证输出为 0 维及 cotangent=-1.75 的广播。链路门为 2e-12+2e-11*abs(expected)。

一个三参数、完全确定的线性 encoder fixture：3 个公开二维输入，7 个输出；weight 为 θ0 M0+θ1 M1，bias 为 θ2 b，输出 profile=固定 base+(1/16)linear。θ=(.1,-.15,.05)，无随机初始化。三个 base driver 不同，所有具体 M0/M1/b/X/base 均在 config/cases 源中固定。

只用一次 functional.linear forward；参数维数是 3，不能冒称 21 个自由 linear 参数均被识别。其 42 weight MAC 和 21 bias adds 仅计此 Linear，不是整个程序算术量。

独立 stdlib encoder 表达式核对输出；对固定标签 base 的校准 MSE 作一次 backward，并核对显式校准梯度。另作一次 value-cotangent sensitivity probe，验证三共享 θ 的全部路径累加。再对 θ 的 3 坐标作 h=2^-14 中心重优化 value FD，2 侧×3 profile×3 坐标=18 solve。这个 value probe 只验证导数，不是训练目标；没有 optimizer 或参数更新。

## 4. 严格工作计数

成功完成时必须逐项匹配：

| 工作 | 次数 |
|---|---:|
| 科学入口 | 1 |
| core solve | 102 |
| 七参数 envelope 评估 | 14 |
| profile FD 方向 / 扰动 solve | 35 / 70 |
| encoder θ FD 方向 / 扰动向量 / profile solve | 3 / 6 / 18 |
| custom value forward / backward | 3 / 3 |
| custom value 中逐 profile 行 | 9 |
| encoder functional.linear forward | 1 |
| encoder backward 梯度到达 | 2 |
| torch.autograd.grad 请求 | 4 |
| optimizer update / 显式应用 RNG 请求 | 0 / 0 |
| 资格检查 | 102 |

102 solves=5 stdlib baseline+70 profile FD+5 batch+1 scalar+3 encoder+18 encoder FD。14 envelope=5 baseline+9 custom-value 行。encoder 两次 backward 分别是固定标签校准和 value sensitivity；只后一条经过 custom-value backward。

core 源界为 reduced≤4386、implicit roots≤4488、H 更新≤287232、残差尝试≤291720、早期更新≤4080。实际调用/完成/更新计数取每份 core 原结果并汇总，失败 core 的 diagnostics 单独保留，不能只用成功前缀冒充全部工作。正常结束另核 residual_evaluations=implicit_iterations+implicit_root_calls。

core 自身的 neural_forward_backward=0 仅限 stdlib core；本协议的 Torch 3F/3B 和 encoder 1F/2B 已另计。旧 80-case 的成功或失败收据均不计为本次执行。

## 5. 真实训练语义

价格、预算、风险偏好、时钟和目标 law 定义了任务。对它们的 value 梯度是改变问题的敏感性；把模型自报 c 调低或偏好改弱，不能称为生成能力或真实 NDU 改善。预算若确实是外层资源决策，也须遵守真实可行约束和真实计费规则。

已知外生量应从真实任务配置提供，生成器训练时保持这些评估量固定。encoder 若估计未知环境参数，必须有独立观测/校准目标，报告误差或不确定性；不能仅靠抬高自己的预测 value 来训练这些估计。未知真实 law 也不会因可微接口而被识别。

本 encoder fixture 同时移动七字段只为压力测试完整链式法则。其固定标签校准是数值示例，不是建议把风险偏好等用户设定改造成自由学习旋钮。没有执行任何训练步，也不报告 probe 前后增益。

真正训练质量生成器需要其输出 Yθ/decoder 改变，并始终按真实固定 p 的效用与成本评价。当前七参数层没有新增独立质量参数；不能把 B 的曲线导数拿来冒充生成器梯度。若将 gθ 扩入同一可证明家族，须保留直接 decoder partial 并新资格；若破坏对称性/凹性，则不能继续声称本 scalar controller 是全 20 维最优。

## 6. 保存、首错与路线

单进程、单科学入口、无 warmup/安装/旧实验重跑。紧凑 launcher 从启动使用 -I -B，create-only 部署到独占 root 后直接 runpy；模块入口为 scalar_envelope.qualify。launcher 在候选 import 前核所有部署原字与 AST，入口在 Torch/数值候选 import 前核 source freeze、所有源码身份与 AST；结束核同一全源身份。

成功产物仅 PLAN.json、TRACE.jsonl、RESULT.json。所有 core 完整结果、35+3 差分观察、Torch VJP 和 encoder 标签/预测均写 TRACE。错误保留 first_error、完整 diagnostics、当前 case、未完成事件、实际计数及已有文件；先登记首错 type/message/diagnostics=None，再清理 diagnostics；清理失败另列并记录位置。在已有主异常的文件关闭失败中，强制进入 cleanup，不抢占尚待外层登记的首因。RESULT 内计数不含其自身写，最后 stdout 提供其原件 pin/size；外层必须按此接合。

120 秒是合作观察门。具体单次请求使用 /home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python，独占 root/key 为 ndu-scalar-envelope-282018-v1，请求 600 秒全生命周期、CPU100、2 GiB MemoryMax；部署、导入、失败序列化/fsync 和收口均在该硬帽内。TRACE≤8 MiB、单事件≤64 KiB、RESULT≤1 MiB、PLAN≤64 KiB，另有≤256 KiB 的 LAUNCH_RESULT；完整请求与 stdin payload 各≤256 KiB。使用一个小 launcher，无子进程。Root 最终接合其留存的环境资格原件与本次实际 Python/Torch 身份；本包不猜测历史 runtime SHA。

路由更改依据是 Root 报告的 Colab busy 与 Kaggle HTTP_ERROR，原失败不删除、不改成成功。本 agent 没有读取这些云失败原响应，也未再次请求云环境。旧 forward qualifier 的 SciPy 缺件不修改其资格菜单；本次新 envelope 资格仅用已存在的 Torch 与 stdlib，不依赖 SciPy。所有派发由 Root 唯一执行；本源包没有 H 或普通 ref 操作。

## 7. 来源

数学依据为 ENVELOPE_ZH.md blob 48a73ee6f7c14ef8299cdd0fbee79bf8c819cfb1，custom-VJP 约定 50b9cc1d457250b377615c3fcd2655a2f5b06937。PyTorch Function 的 ctx/save_for_backward、返回输入 VJP 和 once_differentiable 用法核对官方 Extending PyTorch 文档：
https://docs.pytorch.org/docs/2.16/notes/extending.html

文档核对不代表已安装 runtime 是该版本；实际版本与模块身份由新入口原样记录。当前尚未执行候选、参考 FD、Torch 或 H。
