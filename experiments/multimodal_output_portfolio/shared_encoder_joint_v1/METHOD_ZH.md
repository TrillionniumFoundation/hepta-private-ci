# 共享 encoder：固定真实 law 下的 z + alpha 联合训练协议 V1

## 1. 状态与唯一问题

这是新的 SOURCE_ONLY 受控训练任务。本地只构造公开数据、源码、AST 与身份；Root 唯一派发 H 和写普通 ref。原 scalar/seam/law-VJP/多目标资格不重放，也不把它们的成功当作本训练执行。

同一公开观测经真正共享网络同时生成初态 z 和曲线参数 alpha。每个请求按自己的八原子真实 law 求非 entropic NDU，再对两个训练请求取算术平均；不同公开请求的原子不能拼成一个更大的条件 law。encoder 只见 public_observation 的三个数，id、split 和未来已实现事件不进入网络。

事件 D0..D3/L0..L3 的条件权重、目标矩阵、价格、预算、时钟和风险参数全部固定，不参与学习。早期控制可用公开请求、已知 law 与目标表，真实晚期 J 只用于其 recourse 分支。本任务是预声明的有限合成世界，没有自然媒体或未知真实 law 拟合。

## 2. 参数域与真实效用

L_i=3/2，剩余服务预算为1。两个输出头的 logits 为 a_i、b_i：
z_i=(L_i-1)*sigmoid(a_i)，
alpha_i=[1/5+(2/5)*sigmoid(b_i)]/L_i。
因此 0<z_i<L_i-1，1/5<alpha_i L_i<3/5<log2，初态不从剩余服务预算扣除。

实际质量函数 h_i(s)=(1-exp(-alpha_i*s))/(1-exp(-alpha_i*L_i))，s=z_i+x_i+y_ji。alpha 改变实际前向质量，评价仍用固定真实目标和价格，不靠调低自报成本或概率抬高目标。初态生成成本在本受控模型中规定为共同固定开销，另报告 encoder/solver 实际工作；不能据此宣称自然生成免费或端到端成本最优。

固定输入中最小事件概率为1/20，Delta<=1/2、beta<=1/4，所以 beta^2 Delta(1-p)/p<=19/32<1；另 rho>lambda>=0，目标在[0,1]、价格非负。网络输出域与公开输入共同保持原 Profile 严格 gate。

复用原多目标/nonzero-z source 766a6488a0e6fec82a02c8eaf64cdf1cd6981284 的 AFW/full20D Gamma 门。新的 same-forward alpha 扩展需真实独立冻结 pin；当前不得填未来SHA或占位通过。要求扩展只读 solve.final 同一次前向的 state、h/h'、weights、late_factors、H'，不能额外执行 full/root/solver。

## 3. 同前向梯度与四个固定 arm

固定参数和精确内层最优控制时，Danskin 给最优值对 z、alpha 的固定控制 partial，不需对 q* 本身反向。实际使用接受的近似 q，保存 full20D Gamma、late row residual 和 root residual；它是观测近似梯度，不是机器误差区间证书，也不证明神经参数全局凸。

正确 alpha partial 保留分母导数：
h_alpha=s*h'/alpha-L*exp(-alpha*L)*h/(1-exp(-alpha*L))。

四个 arm 共用实际前向、真实 law、solver、seed、步数和优化器，仅 backward 路径不同：
1. joint：完整 gz 和 galpha。
2. z_path_only：galpha 返回零，gz 原样。
3. alpha_path_only：gz 返回零，galpha 原样。
4. omitted_denominator：gz 正确，alpha 故意只用 h_alpha_wrong=s*h'/alpha，再沿原 NDU 同前向权重相接。

第四项是预声明错误梯度对照，不改变真实前向。每次保存正确 partial 与实际送入 backward 的 partial，所有 arm 按同一个真实目标评价。

共享 trunk 使 z_path_only 仍可改变 alpha、alpha_path_only 仍可改变 z。它们是梯度路径消融，不是冻结输出；被遮 head 自身的28个参数应保持原字，两种实际输出轨迹仍全部保存。

## 4. 网络、训练菜单与失败

CPU float64：Linear(3,6)→tanh 的共享 trunk，再接两个 Linear(6,4) head。80参数、6参数张量。每请求66个 Linear weight MAC、14 bias add、6 tanh、8 sigmoid及输出尺度变换；这不含求解器和序列化成本。

固定种子34101、34102。每种子只随机构造一次网络，再为四 arm deepcopy 相同初值：2次构造、8次clone。初/末快照按 train B2、eval B2 分开计算，保持与训练相同 batch 形状。只有两个训练上下文驱动更新，另外两个只报告。

每 arm 固定4步全batch SGD ascent（最小化负训练均值），学习率1/4，无momentum/weight decay/schedule。先保存完整80维未裁剪梯度，再按全局2范数门1裁剪并更新。没有早停、best checkpoint、按结果选学习率、改活动集算法或失败重试。32次更新，所有正、零、负收益均保留；改善不是通过门。

solver 非 ObservedGapAccepted、原 final_gate 不接受、非有限值/梯度、身份或资源错误时停止并保留完整前缀。正常数值比较失败不改菜单；若仍可合法计算则继续固定菜单并最终 passed=false。错误梯度对照也不被预填“必败”。

## 5. 初值处共享 theta 的完整有限差分

参数顺序为 trunk.weight、trunk.bias、z_head.weight、z_head.bias、alpha_head.weight、alpha_head.bias，张量均 row-major。每种子固定两个80维方向：
- trunk_direction：24个 trunk 参数按顺序交替 +/-1/16，其余零。
- heads_direction：trunk零，56个head参数按顺序交替 +/-1/16。

固定 h=2^-9，每方向重优化 theta±h*d、theta±(h/2)*d，每个端点完整重算两个训练请求。共2 seeds×2 directions×4 endpoints×2 profiles=32次新solve、16次encoder batch F、0B。16次诊断参数写入及16次原字恢复单独计数，不藏入32次训练更新。端点始终从同一公共初值组装，不累计扰动。

保存 D(h)、D(h/2)、R=2D(h/2)-D(h)、全部端点、活动集和残差。外推可消去理想C1接缝的一阶中央偏差，但这里不预知跨区，不按观察选公式，也不把一般多接缝方向当严格误差证书。

joint 第一步未裁剪 value-gradient（负loss-gradient）点乘上述方向，与R比较。四个主FD门固定为5e-5+5e-4*abs(analytic)。这是局部数值诊断，考虑1e-8内层观测gap被差分步长放大的规模，不声称完整舍入定理。其他三 arm 在同初值上的方向值与同一FD的有号差另存，不要求消融/错误梯度等于完整导数。

## 6. 零服务基线、保存与解释

公共initial与每个arm final的四个profile，都在相同z/alpha下另评价五行全零q。共40次full，不再算encoder或求控制。它是原两个日期结构下的零服务基线，不能称立即STOP，因为没有删掉时钟/交付结构。

保存2个shared-initial、8个final的完整80个F64参数：10个raw checkpoint，共6400B，另有manifest。32步的前后参数、未裁剪/裁剪梯度、presence、clip factor、z/alpha、请求值与计数均记录。136次solve原返回和same-forward partial逐次create-only保存，失败solve先保存再拒绝。

报告每seed/arm train/eval初末值与有号变化、输出变化、zero-service对照、实际Gamma/root残差、全部计数与wall time。joint对其他arm的差异可正可负。只有两个训练根，80参数大量方向未识别；不能把可训练数当可识别性或把两个留出根当自然泛化证明。

## 7. 计划计数与资源

成功完整完成时的固定外层计数：
- solve136：shared-initial8、training64、final32、FD32。
- same-forward alpha augmentation136；同tape错误分母诊断136，不新增root。
- 零服务full40，相关H roots200。
- encoder68F/32B；custom value68F/32B。
- Linear forward204；encoder rows136；weight MAC8976，bias add1904。
- 随机初始化2、arm clone8、训练更新32、FD写入16/恢复16。
- checkpoint10/参数bytes6400；joint方向FD主比较4。

68F分解：initial4（每seed两个split batch）、training32、final16（每arm两个split batch）、FD16。原solver每profile10753 evaluations/256 outer/每line40 bisections上界不变，内部实际计数完整累加，不能把136 solve称为136数学原语。

拟新进程H900秒、CPU100、2GiB，科学合作线780秒；准备/序列化/失败收口由外层完整硬帽覆盖。使用既有Torch环境，不安装/warmup/额外child。每solve原件<=16MiB，正常产物<=256MiB，TRACE<=8MiB，RESULT<=4MiB，失败额外<=16MiB。触及帽即保前缀失败，不缩菜单。实际launcher/依赖/owner随最终source freeze独立审阅，当前只是方法与公开输入冻结。

## 8. 训练语义边界

这里z/alpha是真实生成函数的可控输出。如果它们只是对未知环境的预测，则另需观测和校准，并按真实效用评价；不能自由学习坏事件概率、成本、预算或风险偏好以抬高自报NDU。

本任务没有可学习law，不验证非零Dp。将来加入跨批共享law、参数依赖概率、真实外部反馈、不同物理成本或预测/真实目标不一致时，必须重新接全部直接项与预算，当前固定law Danskin不能静默套用。
