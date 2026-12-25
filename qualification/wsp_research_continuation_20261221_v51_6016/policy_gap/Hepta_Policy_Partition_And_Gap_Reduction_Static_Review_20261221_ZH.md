# 完整策略区间与三状态价值消元：独立静审

状态：仅全文读取与数学/源码审阅，没有import、阈值计算、Fraction求值、value pass、native、Actor、DP、测试或候选。原Q56最多28查询、舍入逆像资格及旧实验范围未改。

来源为V51完整原稿`POLICY_PARTITION_AND_GAP_REDUCTION_SOURCE_ONLY.md`，以及`finite_policy_partition.py`和`gap_value_reduction.py`。准确字节和SHA见本目录来源清单。

## 1. 总结论

在固定有限严格DAG、原完整state轴、固定两law、mask/first-legal、完整字绑定和全中间有限的literal RN64单Q坐标语义下，三个结论成立：每状态至多一次策略切换；完整策略区间不超过N+1；对所有状态都使用Aout行动作的固定策略，检查B={24,33,37}在两law下的六个真实价值差符号，与全部638个floor条件等价。alpha/beta消元及d/K三角解正确。

未发现有限DAG主证明或两个条件核的数学阻塞。循环Reset附段需明确“完整候选价值已存在、有限且定义明确”这一额外前提；仅安全子块瞬态并不保证整个循环系统有有限价值。源码仍无实际准入、资源封套和数值资格。

## 2. 完整策略分区

自由Q分数随rank单调，方向可逐状态不同。其余合法分数固定，first-legal将获胜条件变为开或闭半线，所以动作至多切换一次。浮点平台不会增加切换；±0数值并列也不插入第二个策略边界。这依赖逐项RN和全中间有限性，不能转用未知BLAS。

`compile_cells`验证state轴，每state只一条记录，最多一次改变动作。同rank的全部变化先完成，再构造下一段actions tuple；不输出中途半切换策略。tuple是快照，不随原列表之后变化。所有区间非空、相邻无缝、完整覆盖[L,U]，每边界至少改变一state，故C=distinct_boundaries+1≤N+1。

函数接受1..319个state，是通用条件核。实际old33 binder必须另强制恰好319条、原rank域和所有switch的逆像来源；少量内部自洽记录不能冒充完整世界。两个行动作均属于Ain时，membership编译器可省略阈值，完整policy分区却不能省略。

源码保留每cell完整向量，成本含O(CN)字复制及O(N log N)边界排序，`full_action_word_copies`已体现。N+1不是常数工作量或自动限定为N+1次原网络调用。

## 3. 六个符号的充要性

固定一law，令f为原R3完整floor，e=V−f，a=r+Pf−f，则e=a+Pe。策略全state属于Aout，且已核Aout−Ain恰为三个所列动作，意味着每个s∉B均选择共同Ain中的动作，因而两law分别有a_s≥0。

各law独立倒拓扑归纳：B的e按检查条件非负；S节点以非负a和非负转移权加已非负后继，故e_s非负。反方向是取全向量子集。因此充要。只在某根可达部分属于Aout、只检查一law、或遗漏B外负advantage，都不能使用该全state结论。

这不是六次算术操作。B的价值仍可能依赖大量后继；安全state的切换会改变补偿，所以“只有三个异常动作”绝不意味着“四种完整策略”。

## 4. 消元核与独立验证范围

B作边界：alpha_b=0，beta_b是单位向量。S的alpha=a+P alpha，beta=P beta，均非负。B处组合为e_B=d+K e_B。所有原边指向更大state，故B按升序排列时K严格上三角，倒序解37、33、24与源码一致。

`reduce_gap_states`检查精确Fraction、B外advantage非负、非负strict-DAG边、非空行精确归一化为1、B升序唯一。空行按terminal处理，具体动作与law绑定仍是调用者义务；不能把丢失continuation行当成空terminal。重复child边不改变代数。源码也要求零质量边向前，这是可拒绝的输入限制，不是新增价值证明。

重建全e后逐state核e=a+Pe精确残差为0，且六符号与全向量非负等价。在DAG中解唯一，代数自洽。但这仍是新增有理工作，并非独立来源的原保存V金标。若后续再用原完整evaluator逐cell比较，额外pass必须计账；640个两law基本value pass的界不包含全部消元、残差与独立对照成本。

K表示从B出发、在下一B或terminal处吸收的下一B到达概率；它不是跨越中间B后的任意到达概率。所有safe-state动作仍会改变alpha/beta与d/K。

## 5. 循环附段的必要补充

rho(P_SS)<1给出非负逆(I−P_SS)^−1。对于已经存在的有限策略价值，e_S=(I−P_SS)^−1(a_S+P_SB e_B)，因此B非负与全向量非负的等价仍成立。但safe子块瞬态本身不能保证全系统有有限唯一值。

纯解析反例：B中一节点概率1自循环、奖励1；S中另一个节点terminal。P_SS=0，而B方程是V_B=1+V_B，没有有限解。奖励改为0，V_B=V_B也不单凭方程确定唯一值。该反例不影响当前DAG，只要求循环附段另加完整过程瞬态、适当收缩或明确有限唯一价值定义，且不能继续使用严格三角解。

## 6. 目标与下一接口

策略cell内NDU常值，仅在其全部相关输入真是冻结value向量的固定函数时成立。既有objective/generation、完整器官、贡献顺序、资源、uncertainty、归一化与硬门仍需绑定。仅固定policy/law不固定全部NDU。

若使用非负lambda的平方编辑代价，cell内可取距指定原权重最近的可表示数；lambda=0须另冻结同分规则。当前两模块不选全局点，不把旧最小L2点当价值最优。

真实资格还需：完整319状态与switch来源、selected-law边及费用/terminal/floor、完整Ain/Aout实际原件、所有失败cell、数值位上限和原始操作计数、实现/profile、唯一资源封套。源码len≤64行度是声明输入限制，实际源要单独核其适配。当前没有执行或扩大任何科学范围。
