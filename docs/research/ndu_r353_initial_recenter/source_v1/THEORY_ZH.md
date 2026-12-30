# R353 初态五根重新居中：固定目标、固定控制、完整支持界

状态：SOURCE_ONLY_UNEXECUTED。本文件和本目录源码不报告新数值结果。Root 独占实际正常云派发和普通 Git ref。作者没有导入或运行候选，没有新 NN、P160、H 求根、优化、采样、训练或 H 进程。

## 1. 问题及被固定的数学对象

R353 原实验对两个 seed、四个固定公开 context 共八个初态，直接用完整 80 个 theta0 的保存 binary64 words 的实数解释，通过原区间网络得到 z/alpha 的 P160 包围。原 64 个等半径候选区间来自 R350。当前任务只缩小初态值包围，不改变这些参数、公开输入、控制 q、概率 law、费用、时钟、目标或旧候选区间。

原 R353 source bundle：8b751a0ae2f314c1f2d8dae80ded13b9dd837362，2408242 B，SHA256 593b39e98c492643d8c1c5f839b359e033a52611c80ed8905845c8b644bf83ec。
原实际 transfer：625a8ebfc3dd590165572c5a790b57f0299384d1，557836 B，SHA256 fa3d5fa463dd3e33d1f20eadf0cc3fa9268faa0aba8ca831ecf81b41fc9b0570。
原实际 archive：364939 B，SHA256 a1ef391d349334736f3dc7220d0fba2c301253f55bf3754e030a62e30f265c51。
原实际 RESULT：447054 B，SHA256 5c3355b464268170e49432bd1bfd755671214ef2524cf048bc6c4d8edb319b0c。

八个初态全部固定。每个初态使用旧 joint/radius_power=3 同 seed、同 context 的 q，正好是 R353 原先用的 q。新流程读取原 R353 八份 NN 区间及其参数/观测/编码绑定，不再次计算网络。原 R350 的 64 份区间只读，不重放其网络、控制或前向。

## 2. 已保存记录揭示的误差来源

独立原审计 18880 项通过，三次审计器格式停止及最终完整输出均保留；这不等于后继已执行。该审计给出的原 64 个 context 比较为 32 strict_proposal_higher、32 unresolved；32 个 split 比较为 16 strict_proposal_higher、16 unresolved。

保存的 32 个晚期根残差区间宽度约为 1.17e-46 至 1.55e-46，而绝对残差上端约为 4.11e-6 至 1.40e-4。31 个晚期残差严格为正，一个严格为负；八个外层残差严格为正。不能将负残差删除，也不能将残差的正负误读为候选收益的正负。

原 root_at_center 通过整个残差绝对值上端构造对称半径。因此，晚期包围主要受保存中心与当前初态对应根之间的偏移影响，而非残差区间本身的舍入宽度。原中心来自旧 joint/r3 参数下的保存控制解，R353 已将 z/alpha 换成初态区间而有意保留中心。这是合法但可能很宽的证据。

八个外层残差区间宽度约为 6.66e-5 至 8.63e-5；它们由原核的 deadline 质量、四个晚期根区间、完整八 atom 方差、风险项共同传播，随后加上外层中心的偏移。保存记录足以定位这条传播路径，但不能在不重新计算的情况下将外层宽度唯一归因到某一个晚期分支。后继不作这种不可识别的数值归因。

原八个初态值区间宽度均大于其 Gamma 上端。原 32 个 unresolved 的总差值区间宽度中，初态值宽度加 Gamma 上端占比为 0.999972296746552506 至 0.999995369076930336；Gamma 本身占比仅约 0.221 至 0.378。即使仅作无证明效力的诊断、形式删除旧 Gamma，32 个保存可行控制差区间仍全部跨零。因此，不能只删除 Gamma 来制造改进。

具体 40 个根与八个值/Gamma 的原整数端点随 inputs/ROOT_40_SAVED_WIDTHS.json、INITIAL_8_BOUNDS.json 和 WIDTH_DIAGNOSIS.json 全部保留；新的 saved-only 核对脚本仅使用这些整数和原记录，不执行根或区间核。

## 3. 数学模型、完整费用及不变 law

令每个 context 的 H(v)=a v+b logcosh(v)，a=1+Delta*rho，b=Delta*lambda，Delta>0、rho>lambda>=0。对 v<=0，c=a-b>0 且 c<=H'(v)<=a。

四模态质量曲线为 C_i(s)=(1-exp(-alpha_i*s))/(1-exp(-alpha_i*L_i))，效用为目标四坐标平方差的负和。状态为 z+x，在 late j 为 z+x+y_j。z 不扣控制预算。固定全 20 维域为 q=(x,y_0,...,y_3)>=0，sum_i x_i+sum_i y_ji<=1 对每个 j 成立。费用分别为 d·x 和每个 d·y_j；每条真实路径中的费用各扣一次。

deadline atom 为 deadline 质量；late atom 为 H^{-1}(late 质量-d·y_j)。八 atom 固定正整数权重除以总和构成同一 p。完整风险为
F(Y)=sum p_e Y_e-Delta*beta*(sqrt(1+Var_p(Y)/Delta)-1)。
外层为 H^{-1}(F(Y)-d·x)。不是对四个 late 独立取方差，也不是忽略 deadline/late 协方差。原核以全部 28 对 atom 的 pairwise variance 计算完整方差。后继点中心建议采用同一表达式；最终数学证据仍以原 P160 实现为准。

固定 law/fee/clock/targets 不随控制或 encoder 学习而改变。原实数质量曲线对象不等于物理媒体输出，费用未有外部单位标定，公开 eval 已观察，不能称新 holdout 或实际生成优势。

## 4. 任意有限中心都能由原残差核给出严格包围

对固定 rhs<=0，H 严格递增且映射负半轴到负半轴，故存在唯一根 v*=H^{-1}(rhs)<=0。任取有限实数中心 t<=0。假设区间 R 包含 H(t)-rhs，M=max(|R_lower|,|R_upper|)，已验证的斜率下界 c_lower>0。由中值定理：

|v*-t|<=|H(t)-rhs|/c_lower<=M/c_lower。

所以 [t-M/c_lower,t+M/c_lower] 与 (-infinity,0] 的交必包含根。原 P160 kernel 对上述运算向外取整，得到的仍是包含区间。这个证明不要求 t 是正确求根算法的结果，不要求 binary64 残差符号严格正确，也不要求 t 位于原值区间。

逐个 late 使用原 z/alpha 区间计算 rhs 并包围根；外层用四个已严格包围的 late 值与原 deadline 区间构造 rhs，再对外层中心应用同一定理。依赖丢失可能让包围变宽，却不会让包含性失效。

新 point helper 提供 finite t<=0，仅作为建议。它的浮点 residual、observed bracket、64 次二分、停滞次数及最终残差全部保存，但都不当严格根证书。原残差核若无法确认 rhs 非正、斜率正、事件边际正、质量凹域或预算可行，则失败停止，不能改阈值补跑。

## 5. 点中心方案的固定有限合同

每个 z/alpha P160 区间先用精确 Fraction 求两端平均，再转换为 binary64。中点及转换后的数值只用于建议中心；即使舍入偏离一个极窄区间，最终核仍使用原区间，绝不把中点当新目标。

每个 context 计算四个 deadline atom、四个 late rhs。先求四个 late 建议中心，再将它们代入同一完整八 atom 点公式，求一个 outer 建议中心。每根固定：

1. a,b,rhs 为有限 binary64，a>b>=0、rhs<=0；
2. 用 a,b 的精确 dyadic 差 c_exact 构造 far=max(1,2*|rhs|/c_exact)，转换为 float 后必要时仅向正无穷 nextafter 一次，明确验证不低于精确 far；
3. 观察 H(-far)-rhs 和 H(0)-rhs 两端符号，不满足则失败；
4. 固定 64 次二分，不因残差为零、midpoint 停滞或猜测已足够准确而少做；
5. 最终中点再观察一次 H 残差。

因此完成时每根 67 次 H 观察，40 根共 2680 次，2560 次二分更新。rhs=0 仍按同一 64 次菜单；正零/负零为合法有限非正数。此 helper 未被冒充为此前已资格的独立 H solver，也不回放旧资格。

logcosh 在 |x|<=1 使用 log1p(2*sinh(x/2)^2)，其余使用 |x|+log1p(exp(-2|x|))-log(2) 的固定 binary64 常数。全部 math 调用与根更新前后分别计数。浮点非有限、端点不合法、位数/工作/时间帽或 IO 错误均保首错与已有前缀，不更换算法重试。

## 6. 原 P160 接口保持原字

source/enclosure/interval_model.py 12051 B / SHA256 f6529bc4679c35eaa6e96dbc02ee6e4989c4d1c7c6479b4b33ac76ba55db3e72 原字不变。arithmetic.py、transcendental.py、model.py 亦逐字继承。

接口为 evaluate_saved_intervals(candidate,work,initial_intervals,alpha_intervals)。initial/alpha 为原 R353 保存区间重新构成的原 Interval 类型，同一 Work 实例。candidate 是原保存解的临时深拷贝，仅四个 final.late_roots[j][0] 及 final.outer_root[0] 被替换。恢复这五个数后，完整 canonical 对象必须逐字等于原对象；profile、q、所有其余字段保持不变。原 status/final_gate 是历史原解的字段，不表示这份临时副本得到新的优化接受。

原核自动重新计算完整前向、所有 20 个控制偏导、四个 z 偏导及四个 alpha 偏导；alpha 分母的导数保持原实现。原保存梯度仍只是旧参数参考，输出字段称 reference_difference，不作为同参数误差资格。

八次 forward 与 40 次 residual enclosure 是新的科学计算；它们尚未运行。网络与控制优化为零，不能把这点写成零计算。

## 7. 新最优值界仍必须包含完整 Gamma

原固定域和正边际/质量凹性门成立时 V(q) 是该 20 维可行域上的凹函数。对任何可行 q，
V*<=V(q)+Gamma(q)，
Gamma(q)=max_{v in Q} grad V(q)·(v-q)>=0。

该域的线性支持函数为
h_Q(g)=max(max_i g_xi, sum_j max(0,max_i g_yji))。
第二项含零，故整个式子已经包含零服务顶点。原核用完整控制梯度区间向外计算 Gamma，而非只用 early 部分或独立 late gap。

若新原核得到 V(q) in [L,U] 和 Gamma(q)<=G，则 V* in [L,U+G]。重新居中可能同时减小值区间和梯度区间传播造成的 G 上端过估计，但不能消除 q 真正的次优性。新 G 不被删除，不假定严格变小。

旧 proposal 最优值界为 [Lp,Up]；新初态界为 [L0,U0]。每个比较为 [Lp-U0,Up-L0]，全部原 64 个 proposal/context 被保留。原两个 train context、两个 eval context 各等权平均，P160 端点相加后用 2^161 作分母，得到 32 个 split 比较。

classification 仅按严格下端正、严格上端负、恰为零、否则 unresolved 决定；所有类别均允许科学菜单完成。没有按结果选 seed、arm、半径或 context。adopt 始终 false。

## 8. 不相交旧界、不改 q，不预言未决结果

本次输出保存原 R353 的全部 64/32 比较、旧八个根记录/值/Gamma、以及新完整记录。新分类直接使用本次原核的原始新界，不与旧初态界取交，也不以选择较窄者来掩盖一次失败或变宽。区间相交在数学上可能合法，但不是本次菜单。

本次仅研究中心偏移对同一目标的证据宽度影响。若新包围完成后仍有 unresolved，它们继续保留。只有之后另行冻结的控制优化任务才能改变 q；不能把本任务的中心提议称为控制优化，也不能用它宣称神经参数全局最优或物理质量优越。

