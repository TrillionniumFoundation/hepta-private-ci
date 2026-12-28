# 一次执行合同

## 1. 固定目标与两个梯度

训练行完全复用旧 even-parity 8输入 × 六种 warmup 的48行，顺序由 pattern 升序、prefix 升序固定。每个 owner 从115个零字开始；两臂只在四个 residual 观察槽的可见性上不同。策略参数不改变生成树的 raw、硬字节、终端质量、路径支持或每路径费用。

每行都实际完整 forward：5个决策节点、16个强制叶端、21节点、576原F64词。路径为根Stop、四个 refine→Stop、16个 refine→refine，共21条。每个前向后立即保留全部 hard path metrics，包含完整原 log probability、硬字节、Fraction gross/fee/net以及 `float(exact net)`。原 NDU 的后置 P 和根外 warmup binary64扣费保持原字；不把它偷换为外部 hard exact-fee 的另一个舍入顺序。

令路径 log law 为 L，固定净硬值为 h，则行指标为

`H_i = -(LSE(L - 4h) - LSE(L))/4`。

完整梯度是 `sum_p (softmax(L)_p - softmax(L-4h)_p) grad(L_p)/4`。每条路径的所有真实决策均进入 log law；强制叶端没有额外策略或费用。五个节点对共享115参数的贡献全部累加。logit到affine的链保留 `4*SPAN*sigmoid*(1-sigmoid)`。上下文用 hard CE 自己的 posterior 加权行梯度，不能用 NDU posterior，也不再重复微分该已经用于VJP的权重。

NDU 梯度仍调用旧完整 `model.reverse` 和 `model.aggregate`，没有冻结孩子 Q。四个旧源码身份见 metadata/INHERITANCE.json；其余原函数不改。前向和梯度都来自当前 owner 的本次调用，任何旧返回只作为来源，不冒充新调用。

## 2. 有限候选与真实进步门

非零 g,h 使用 `d0=g/||g||+h/||h||`，随后按原110权重/5偏置两块的范数用同一个正比例缩放，保证每块步方向范数不超过1。保存 g/h、四个norm、未缩放/缩放方向和两个内积。实际还以 Fraction 检查保存 g/h 是否精确反向共线；这种情形明确 HOLD，不靠归一舍入噪声制造方向。若 g=0、范数下溢、非有限或无法确认 g·d>0、h非零时h·d>0，也只按本规则 HOLD。h=0单独用g，再依实际有限hard门判断。

第一步为 `alpha1=min(1/16,forward_box_distance/2)`。第二步在h非零时固定为

`alpha2=min(alpha1/2, .75*gdot/(90*d2), hdot/(50*d2))`，

h=0时为alpha1/2。50/90仅是可达固定终端精确实数参照界，完整证明及域附注以原字随包；不声称实际F64程序有该Hessian界。两步、两个完整115词 owner 在运行前由同一 direction 返回先保存，不做坐标clip。第二候选若下溢、产生原 owner 或与第一候选重字，只记录 rounding-limited skip，不执行无意义的重复rollout；第一候选仍可先完整评估。每轮最多两个新训练候选，接受第一个通过者。

每个有限trial重新执行48完整 forward/path metric与两个context。接受前必须核：owner原字等于保存before+step×direction；方向梯度来自本轮实际center；每行顺序唯一且同一训练48；所有硬terminal、fee Fraction及对应F64词与本次初始表逐一相同；完整typed原件已有durable ACK。随后判定

1. `trial.H >= initial.H`；
2. `trial.J >= current.J + .25*alpha*gdot`；
3. `trial.J > current.J`。

第三条防止Armijo增量舍入消失后把原地不动称为进步。保存threshold、increment、全部比较原字及threshold==current标志。阈值舍入受限、第二步无可表示变化、有限trial拒绝均保留原件，不加容差。不采用trial后，当前owner、目标与hard floor保持原字。每轮方向必须严格共同上升比仅要求全局floor更保守，HOLD不能解释为不存在其他可行方向。

## 3. FD、训练与验证顺序

每臂只在零初值上做两个固定方向、正负各一个完整48训练行batch；同一端点同时供NDU/hard两项检查。共8个端点batch、8个FD报告，步长与容差继承原protocol。原中心差分、analytic dot、误差和容差先持久化再判定。失败不重试、不换方向、不调整容差。该检查只有有限方向经验含义，不能证明全域梯度正确或真实CE误差。

每臂最多16个完整center，每center都有48原NDU row reverse和48新hard row gradient。下一center会重新forward，不把上一trial返回称为新调用；两者相同owner的J/H原字须一致。最终两臂 owner 及全部接受/拒绝 history先冻结，之后才构造新的48进度验证行。验证零初值/最终owner各一次；没有梯度、候选选择或模型重选。

验证只用两个固定基线：旧训练已经选定的单步schedule[0]，以及pre-entry Stop。其来源公共RESULT随包固定；不在新验证上重新选21菜单或运行DP。基线没有actor费用，这是原合同差异，报告不得把全部gap归为表示误差。

## 4. 留存、读回与失败

每个原始request先完成文件fsync和逐字readback，再调用primitive。完整return或原异常先保存再进行任何后置断言。typed原字保存binary64、Fraction、bytes、tuple/list及此前receipt引用，原INDEX足以无损恢复。Store写入失败不会发ACK；已完成前缀、未索引尾部和open-call前沿全部保留，不能宣称完整通过。

`saved_reader.py`不导入model/control/hard_gradient/experiment，不调用exp/log/quantizer/forward/梯度/新FD或DP。它逐帧SHA、完整raw分区、请求返回与引用核验，并用已保存值检查owner/路径费用、context输入、候选算术、严格门、两臂冻结顺序和实际分支计数。保存数的有限四则检查不是新实验。失败后仍继续字节扫描，语义scope明确未完成，不假冒全图通过。

正常HOLD可有protocol_complete=true，但accepted_updates和status明确给出，不把protocol pass当质量获胜。异常/超时/保全失败则normal非零，不补造缺失结果。close全过程——INDEX、读回、source after、PROCESS、ZIP全成员、receipt及最终stdout——共用唯一绝对截止 `min(entry+3000, math_end+600)`。到期直接`os._exit(124)`，不再unwind重I/O，也无receipt宽限。原始数据和封口错误均留在已有前缀，根保留真实normal。

## 5. 实际授权与适用限制

源码安装器只全字SHA/CRC/EOF、create-only复制和AST/compile，不import候选。科学入口默认授权false，必须由根填真实commit/tree/source MF、预注册清单SHA、同任务执行库存观察SHA和资源合同。库存字段是外层操作来源，不是此进程自行证明未执行；根必须先避免与并发同任务重复。

本片没有统一实数J/H外包、没有共享网络全局最优、没有新自然数据、没有foundation或生成器训练。另行strict-value接口如以后接入，必须另版本冻结，不能把本次Mode A结果追认成实数保证。
