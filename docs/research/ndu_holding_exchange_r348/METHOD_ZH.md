# Holding 交换原件的独立保存数据审计

本审计是历史保存数据复核，不是新资格实验。固定 Git ref 为 28cb55193e2fb9373c293635dd464d9910f3790b；实际科学原件来自 holding_exchange_actual_rog_v2，当前只消费父节点已读回的四个文件、完整二十页运输回执及 Git 发布的源码/资格结果。

## 固定范围

29 件 Git 源与既有报告、4 件原结果、4 件运输回执共 37 件先按同一文件描述符复制、前后九字段 metadata 与完整 hash 核对。候选全部不导入；六个当前 Python 文件及声明证明全文阅读，全部九个含历史 Python 文件只做 AST。V1 七件历史完整保留，未执行。

固定检查全部 4628 行、240 个 gain 项、120 个既有资格记录（含 96 对线性保存值），不抽样或更改阈值。所有原分子分母由十进制字符串直接构成 Fraction，并核最简和正分母，不经过 JS Number。

## 独立结构方法

不调用原 legal_actions、graph_checks 或任何 solver。按进度 (t,i,s) 的闭式阶段次数计算已耗四轴：text 初始化一次（t>0），advance 为 max(0,(t−1)//2)，readout 为 t//2；image/speech 的初始化/readout 分别由其进度达到 1/2 决定。297 个声明进度向量中只保留四轴余额非负者。其阶段费用非负，任何遵循单服务阶段顺序的前缀都不会增加到最终消耗以上；又 P+C≤37<43，因此每个这样的进度在 slot≥P 时可达，owner quota 不阻断任何该集合内前缀。

故 states=Σ_p(37−Σp)，edges=Σ_p(36−Σp)(1+n_next(p))。这两个闭式整数计数独立对接原 248/521、971/2000、2187/5584。再逐行验证固定 slot/progress/action 次序、唯一性、WAIT→A 与 A→WAIT 两个配额门、共同终点、四轴余额、holding 下降及每条完整前缀的严格门。

## 精确算术

实际 rho 与 epsilon 从原 Python/JSON binary64 转成精确 dyadic。七权重为 ceil(delta*rho*c_ticks)+256。对每个保存 gain 项，直接核 (w−delta*rho*c_ticks)/(10^10*(1+delta*rho)^(slot+2))，并精确比较原 epsilon；不计算新的非线性 NDU 值或最优策略。

对 96 对已保存线性值，按冻结菜单顺序恢复声明输入，用线性方程残差与闭式差直接核对：A^(k+2)E=V−d−h_after−A(d+c+h_before)，A^(k+2)L=V−d−c−h_before−A(d+h_before)。不执行原 inverse/linear_paths/reference 入口。

保留十一项原 expected-rejection 回执和两项弱余量记录，只核记录/源码关联与已有数值恒等式，不重新调用这些拒绝分支。

## 结论边界

该证明的无逆序结论适用于这里的确定成功轨迹及同一核/共同前缀/无新信息/两个顺序均合法的商状态。随机策略中仅以小概率可达的交换，其初值收益还需要概率和风险传递，不能仅凭可达就使用未加权严格下界。这里不扩展到此对象。

这些 holding 权重是明确新增的时序目标，不能解释成已标定物理延迟或语义收益。原完整 planning 费对照的三档负结果仍成立。37 件输入在审计结束再次核 metadata/hash；脚本保全部检查、每行复核记录、主错误与独立清理错误。资源只是一段最长 120 秒/输入不超过 16 MiB 的本地 stdlib 保存数据审计，0 H、0 候选导入、0 模型、0 native、0 优化、0 非线性求根。

