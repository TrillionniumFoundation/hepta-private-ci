# 有限 fixed-η 风险滤波参考：独立静态审阅

状态：最终源静态通过，保留下述明确域；没有 import、AST、模型、科学计算、H 或 ref 写入。

## 阅读与结论范围

本审查全文阅读原706行及最终窄差分，最终三件714行；源身份如下。

| 文件 | 完整 Git blob | 字节／行 |
|---|---|---:|
| finite_risk_filter.py | 8cd799671b7d25d0e8a6ba2268e5c275e5c4af05 | 8,189／217 |
| verify_finite_risk_filter.py | 3b40b9e3b2db7d6689861437a15b8a86057377e6 | 18,756／385 |
| CONTRACT_AND_CHECK_PLAN_ZH.md | 1daa4b1b456578d0fd4d17051f0253f56f88b35d | 8,586／112 |

核心3行docstring、检查器2字段、合同3句及pins逆替换均逐字恢复已全文读原稿；递推、原始路径、工作量和阈值未改。
审阅对象是 η=ln2、整数净收益的有限合成联合 law，不是当前 Rust 生产模型或自然任务。
在下面明确的同支撑、可行性及资源域内，未发现滤波／DPP／原路径对照的数学或实现阻断。
静态通过不等于计划运行通过；planned 路径数、拒绝数与预算必须由唯一实际原件确认。

## 1. 更新与值函数

每个 (k,s,a) row 的 (s′,r,o,count) 保持为同一 atom；概率是精确 count/row-total。
aggregate 分别累积 b_s K 与 risk_s K·2^(−r)，没有把 r、s′、o 的边缘重新拼接。
physical_update 除真实 p_o，reference_update 除预先给定的正 q_o；物理 b 仍除 p_o。
从 root 的 ν=ρ=b 出发，逐步保持 ρ=Lν、L=∏p_o/q_o，以及相同 β 和当前真实预算。
true p=0 时，支撑相容性使全部 tilted 分量为0；reference 仅返回零贡献，physical 拒绝。
terminal_value 保留 risk mass，并对终值逐状态加 2^(−G)；没有先归一化掉路径的历史奖励。
DPP 最小化 partition；对应最大化 −log(partition)/η，单调方向正确。
q 正且动作的物理可行域不依 q，枚举后续树的线性正齐次性消去参考测度的选择。

## 2. 被发现并收口的 policy 返回域

原核心在 rho 总质量0时提前 return(0,None)，对 u.mass=0 也不再构造子树。
admit 接受 supp(risk)⊆supp(b)，因此一般锥上可能有物理正概率、零风险权的非终端分支。
这个 None 不能当作已提供完整可部署的 policy；rho0且空菜单时的0也不是空策略集的最优值。
最终合同已把它明确列为代数零质量扩展，并把一般 strict-subset 输入限为 value-only。
完整 policy 的保证只对非零且 supp(risk)=supp(b)、预算可续的初态成立，且仅要求物理正概率历史有决策。
有限整数 r 的 2^(−r)>0，使这一同支撑性质逐节点保持；此域下 p_o>0 必有后继 risk mass>0。
因此省略的非终端子树只对应 true p=0，合法物理轨迹不会得到无动作的 None。
这里没有声称通过注释修改新增了生产能力或修复任意锥上的完整部署树。

## 3. 可行性与信息集合

legal 同时检查当前 mask 和 cost[a]+minimum_suffix[k+1]≤budget。
因为本模型 future mask 只依层 k、成本只依 action，suffix 各层最小成本之和是精确的可续性条件。
这不是对未知随机成本或期望预算的近似；那些域没有被加入本实现。
原 oracle 仅用观察前缀计算 policy 的 breadth-first 槽位；隐藏状态与奖励只进入真实 path 求和。
所以穷举不会给 actor 泄露 s/r。budget 沿各 path 实扣，净 reward 不再次减同一费用。
同一 observation history 的风险态可由既定已观察历史／动作计算；DPP 没有选择未观测隐态的动作。

## 4. 独立检查与固定覆盖

oracle 从原 rows 的 counts 直接展开隐藏路径、累计全部 reward+terminal，再用整数二次幂求 partition。
它不调用 aggregate、filter、tilt、terminal_value、DPP 或 model.legal；两种推导共享输入 law，不共享递推实现。
主模型全部128个 observation-history 策略都在 budget6内；每个原128路径，共16,384。
两 q=(1/2,1/2)/(1/3,2/3) 分别过滤，逐正概率前缀核 ρ=Lν；DPP 的返回树还要映射回原128策略。
Regime4策略×4路径的 9/16、1/2、5/8、9/16 与 beta/mass 小例是不同机制门，不应称全局学习收益。
计划总16402原路径、265次固定policy过滤、8成功root DPP、2预定DPP拒绝和23项指定拒绝均未由本审执行。
原拒绝核异常类型与预定原因；不是把任意异常都登记为通过。

## 5. 身份、资源与原件

Kernel 只接受固定小维数、immutable tuple、正整数 count 和有界 Fraction，并冻结全部原字段的 digest。
这是可信 Python host 的对象不可变性；不是对反射或恶意改动的安全边界。
主 Work250000 是算法显式计数，不覆盖每项 Python 验证、序列化、临时 Fraction 或 OS 工作。
CPU5/6、wall10、AS128MiB、FSIZE2MiB 必须由 root 实施；静态审查不能预告一定完成。
路径 JSONL 每行及总大小有界，逐policy flush；pending_policy 保存已返回的 oracle 和两q进度。
失败保已写原件，强杀不保证最后内存状态持久化；不得补造未完成 path 或把失败运行重标为通过。
源在同次 raw bytes hash 后 compile/exec，结束后再核源 hash；本审未执行这段机制。
父层应按实际全文件重算 hash、检查路径数量与 JSONL 完整性，不能只依子报告自报。

## 6. 保留的未闭合项

当前输入是冻结有限合成 K；实际自然系统的 hidden-state 充分性、参数学习、总体误差、连续时钟和四模态 encoder 均未闭合。
没有输出 CE 的浮点近似，也没有承诺样本泛化；精确 Fraction 仅覆盖声明的有限 law。
candidate_accepted=false、production_authority=false 必须保留。
