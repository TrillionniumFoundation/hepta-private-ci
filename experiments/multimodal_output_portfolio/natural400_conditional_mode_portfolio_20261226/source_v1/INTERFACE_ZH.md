# 最小接口：先准备固定表，再进行有限路由

本片仅包含未执行的纯数学原型 conditional_route_lp.py。没有结果恢复器、真实router、抽签器、监督器或新资格计划；没有调用旧LP18，也没有读取joint RESULT/eval。完整物理来源验证与付费执行仍由后续单独冻结的reader/profile承担。

## Python接口

Point(loss: Fraction, external: Fraction)
Row(identity: str, visible_class: str, weight: Fraction,
    static: Point|None, dynamic: Point|None)
Problem(owner_identity: str, contract_identity: str,
        ceiling: Fraction, rows: tuple[Row,...])

compile_problem(problem) 返回 A0/E0（含全部强制贡献）、A_fixed/E_fixed、各自由类static/dynamic加权系数和a/b，以及原行到固定概率/free_index的完整映射。

solve_relaxed(problem) 返回明确可行/有限表不可行状态、全部最多9个dual断点及返回值、完整类q/原行q、loss/external、dual_price/value和至多一个分数类。verify_relaxed从原Problem重建规范输入，验证映射、q域、对偶、box最小化、互补与primal=dual。它不认证真实bank/owner来源，也不证明声明的visible_class确实input-only。

solve_deterministic(problem) 返回全部最多256份二元表、其精确loss/external/可行状态与固定lexicographic tie的选中表。这是另一策略类，不能把随机LP值叫确定性最优。

代码只接受正Fraction和1…8个正权重行，权重精确和为1；自然实际reader须更严格要求原8行、各1/8与完整顺序。identity字符串仅是显式标签，不是签名或owner注册表。Point已经包含所有费用；代码不计算exp或另加tariff。

输入每Fraction至多512bit；中间/结果上界32768bit。超域或算术失败抛出异常，不返回“策略类不可行”。临时大整数可能超结果门后才被拒，未声称预拒所有超位分配；循环有固定有限上界，实际CPU/内存/失败保存门尚未冻结，也未声称全部Fraction primitive已计费。

## 自然400 reader前置条件

1. 同一完整owner、kernel、C0/time/fee profile；static/dynamic原packet顺序逐行一致。不能以旧anchor static替代当前θ static。
2. 全8 actual_hard硬payload、完整联合目标law和固定评分；动态所有可能路径合法。proposal均值、Gaussian bars和head soft proxy不可入表。
3. NDU每行来自原context_values words；外部矩来自完整物理路径和已含全部净费用的terminal moments。只给整体CE/NDU标量必须拒绝，不能猜逐行贡献。
4. 明确系数语义：精确声明的F64系数、有效实数区间上界或另冻算术合同。保存mass的精确乘和不冒称原logsumexp最后一字；新增exp/log都计输入/返回/费用。
5. visible_class来自预声明允许视图，不含target/未来符号/生成后评分。同键同q；未见输入fallback和特征工作在profile中固定。
6. 路由不改模式初态/时钟；共享前缀工作真实核销，抽签/选择费显式。原cap52按每条可能路径检查。原dynamic含depth2的52单位路径，额外工作不得靠平均成本掩盖。两模式都调用root actor，不能由operator名字或共同feature推断免费复用。
7. None仅表示预先声明的不合法模式；不能把丢失返回、旧失败或不完整评分偷偷变成强制动作。预期完整两模式但缺原件，应报告input_invalid。
8. 原历史B不变。完整来源和成功门由正式reader负责；数学dataclass不提供认证。

## 与当前all-nine的边界

原ac41及其独立资格源码都不修改。固定θ路由不能自动覆盖其他owner。要承诺相对all-nine弱提高，必须把原真实合格完整项作为不运行付费router的独立旁路保留，并在统一全8硬目标/费用/CE门下选择。若额外继承原mode gate，仍须逐项验证；若允许旧全局不合格但完整评分的模式成为条件组件，须显式设为新方法并对完整路由验收。

training_checkpoint与deployment_selector仍分开；学习路由不改原checkpoint或旧selection结果。没有训练/eval数据入口的纯LP不能自行证明这条数据边界，正式流程须隔离接口。

## 后续最小顺序

先冻结来源reader和实际路由收费/硬cap，再冻结少量独立手写数学见证资格，之后才能读取指定训练原件作新的有限诊断。资格应覆盖固定贡献、可见碰撞、b正/负/零、λ=0、阈值活动、仅一分数类、不可行和无自由类；本片没有把这些建议作为已冻结矩阵或已通过测试。所有新候选的最终接受仍以全8真实硬生成/评分和原B为准，或明确另行发布仅复用原完整硬返回的合法离线评分合同。
