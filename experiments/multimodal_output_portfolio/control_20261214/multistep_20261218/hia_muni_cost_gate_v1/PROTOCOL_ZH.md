# MUNI 动态 NFE 费用门 v1：供审查的源码契约

状态：尚未做 HIA verify、native build、VM/native 调用或真实模型接线。此目录准备预算可行性与整数 argmax，不声称 NDU 在 HIA 中运行。

## 状态、预算与控制时域

函数 `select_muni_action(prefix_step:i32, budget:i32, horizon:u32, score_0:i32, score_1:i32, score_2:i32, score_3:i32) -> u32`。

prefix_step=k 只接纳已注册的 0、1、7、25。budget=B 是继承前缀之外还允许新花费的 batch NFE，不是总 cap。已完成前缀成本为 2k；保持 `0 <= B <= 50-2k`。负预算、超额预算或错误 k 返回 INVALID=4294967295；i32 范围外值由调用边界在进入 C ABI 前拒绝，不能依靠 ctypes 的整数截断。

horizon=H 计剩余控制决策次数，包含终止决策；不是 sampler 的模型步数，也不是 NFE。H=0 返回 INVALID。一次合法宏动作消耗一个决策，无论该宏动作包含多少个 model step。已经交付的终态由外层终止，不再次请求选择。

| ID | 动作 | 当前新增 NFE | 后继 FINISH 预留 | 所需 H | 结果 |
|---:|---|---:|---:|---:|---|
| 0 | FINISH | k<25 时2；k=25时0 | 0 | >=1 | 交付 endpoint feature |
| 1 | ADVANCE_TO_1 | 2(1-k)，仅k<1 | 2 | >=2 | 未交付前缀，H减1 |
| 2 | ADVANCE_TO_7 | 2(7-k)，仅k<7 | 2 | >=2 | 未交付前缀，H减1 |
| 3 | ADVANCE_TO_25_AND_DELIVER | 2(25-k)，仅k<25 | 0 | >=1 | 直接交付原endpoint，结束 |

动作3已经到达原注册 endpoint，不能再要求一个 FINISH 决策或重复扣 FINISH。若从保存的k=25前缀显式请求 identity FINISH，该动作仍计一个控制决策、新 NFE 为0；它不同于一个已经交付完成的控制过程。

每个候选先检查当前成本 c<=B，再检查 reserve r<=B-c。任何选中的非终止 advance 都有至少一个后继决策和2 NFE可用。H=1 时只允许 FINISH 或到25并交付。初始k=0的完整候选路径成本因此是2、4、16、50；其中4和16对应 advance 加随后 FINISH，至少需要两个控制决策。k=1/7处必须扣增量，不能再次扣完整初值路径成本。

## 排序语义

只在合法可行动作中选整数分数最大者；平局固定选最早ID。分数可以取完整i32范围，包括I32_MIN。显式 seen-valid 状态与 INVALID 初值避免用一个合法分数值充当不可行哨兵。无可行动作返回 INVALID，不能偷换成免费输出。

分数是外部提供的排序输入。本目录不训练critic/actor，不把分数称为NDU Q，不做浮点量化，不把旧五动作actor直接套到新四动作集。自然任务NDU策略、模型质量与全模态推广仍须各自验证。

## 与当前真实生成器的接口边界

外层须先验证冻结模型、source、context/noise、prefix state和receipt身份，计算B=nfe_cap-2k，再形成不可变调用参数。已花费前缀不重跑、不退还。HIA返回动作ID后，调度方须重新绑定同一前缀与预算所有者；这个纯函数不提供事务、别名锁或持久化唯一消费保证。

动作0调用已冻结TerminalAction；动作1/2沿原网格推进至指定k；动作3推进至25并在同一控制动作中取回endpoint。实际entered/completed NFE、MAC、输出和后状态应按动作联合记账；异常已进入的模型调用仍花费，不能因失败退款。HIA算术门不替代这些真实执行回执。

## 上游依据

上游固定为 Hepta e38e998b0a7c3cccc546a2867706134036081ccd，复用原251文件快照，见SOURCE_BINDINGS.json。该版本的 [opcode catalog](https://github.com/TrillionniumFoundation/Hepta/blob/e38e998b0a7c3cccc546a2867706134036081ccd/hepta/hia_opcodes.py) 将checked减乘标为trap effect；本程序显式声明该effect，源码保护证明见PROOF_ZH.md。实际 [native emitter](https://github.com/TrillionniumFoundation/Hepta/blob/e38e998b0a7c3cccc546a2867706134036081ccd/hepta/hia_program_native.py) 支持所用compare/bool/select/checked整数运算，并对第七ABI参数读取栈槽；这些源码事实不能代替新程序的实际native验证。

