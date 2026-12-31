# First-passage/reset v1 实现合同

状态 SOURCE_ONLY；仅源码、静态 AST 和身份核对已进行。没有候选执行或科学 PASS。
本目录是新的独立来源，不修改 Poisson nonlocal 包、原 HCSN、已冻结 tail 菜单或既有实际原件。

## 1. 两个实现共同的物理合同

Config: reset_position 是 1…16 的正整数，hold_ticks 是 0…8 的整数。
State 完整字段：
position、age、resets_left、ticks_left、elapsed、resets_used、
mode(active/guard/horizon)、first_hit_tick(−1 表示未命中)。
首达时刻是诊断标记，不参与未来动作/转移；其余字段为动态状态和预算记录。

ticks_left≤12，初始可用与已用 reset 合计≤4；坐标/age/时间界由剩余 ticks 预检，
没有隐含 wrapping 或浮点容差。拒绝 bool 伪装整数。
物理步长在固定菜单为 d=1/16、格距 ε=1/4、σ=1。
源码以整数 ticks/格坐标表示，不进行浮点空间换算。

优先级：
1. 已 terminal 保持原停止记录，不追加 fictitious 时间。
2. ticks_left=0：horizon terminal，优先于同一 tick 的 reset。
3. position=0 且有预算：立即 reset，扣一次事件预算，age←0，不耗物理 tick。
4. position=0 且预算为零：guard terminal。
5. age<hold_ticks：确定性等待一个 tick，position 保持 reset_position。
6. 其余位置：以 1/2、1/2 做 −1/+1 格步，再应用同样终端/guard 优先级。

如果 horizon 的最后一步恰命中 0，记录 first_hit_tick，但不再 reset。
这是离散模型必须明确的正概率 tie；连续 Brownian 的 τ=T 对固定起点概率为零，
不能据此忽略离散源中的更新顺序。

resets_left=0 的内部位置仍活动，直至触边或 horizon。
它与“quota=0 立即停止”的模型不同；源码/证明/菜单采用同一版本。

## 2. 独立算法与比较对象

lattice_first_passage.py：
逐 tick 正转移，完整状态字典归并；normalize_boundary 单独处理零时长边界。
输出 Fraction 概率，精确保持整个状态 law。

reflection_renewal.py：
只复用 State/Config 类型与输入域校验，不调用 one_tick、advance 或 normalize_boundary。
用二项式反射 survivor 核和精确 first-hit ballot 质量，
按首次命中时刻递归处理剩余 ticks；hold 先确定性消耗其实际等待 ticks。
比较的是完整 State→mass 字典，而非只比较位置边缘或事件计数。

一个风险法则在此处包含同一场景的 age/quota/elapsed/terminal 联合状态。
将两个 x 相同但 quota/age 不同的状态合并，会改变 continuation；
固定 J01 正是这种反例的可执行接口。

## 3. 费用和 h：防止跨合同外移

resets_used 是事件收费的完整记录，不是免费 reset。
若支付 K，实际边界应在该事件阶段用 −K+continuation。
本次 J02 取 K=1/8，后继固定值 3/8，边界值 1/4。

本菜单只对 J01 的单个物理 tick 使用 identity-h 固定标签 NDU，
对 J02 的即时边界直接读确定值；没有一般 h 的数值根。
对于真实 h_d(v)=v+d g(v)，positive-clock h 只能用于实际等待/运行阶段。
费用受状态或输出影响时放入该阶段完整 law，不能将随机费用替换为均值外移。

宏步 first-hit renewal 是概率核恒等式，不是非线性递归效用恒等式。
本源码没有把整个 12-tick terminal label 合成一次 NDU 当成真实递归值。
F6 的连续递归值另由首达停止 BSDE 和预算下降定义。

## 4. 冻结有限菜单

12 first-hit 案例：x=1,2,3 与 steps=1,2,4,6 的固定笛卡尔积。
这些例子的 horizon 比执行 steps 多 1，避免把命中时刻统计与 horizon priority 混淆。

12 reset/hold 案例：全部列于 MENU_SPEC；包含初值恰在 guard、quota=0、
多次 reset、hold 初段及 release、最后 tick 恰触边。

4 个边界合同：horizon 优先、即时 reset、无预算 guard、确定 hold tick。
2 个风险接合：同位置的两个完整状态；零时间 h/费用反例。
6 个拒绝：reset_position=0、负 quota、负 age、非法 hold 位置、
步数超过 budget、horizon 超过 12。

计划 36 cases、124 predicates、24 个全 law 比较；
没有预填实际原子数、耗时或成功计数。
谓词数量 12×4+12×4+4×3+2×5+6=124；一个字典相等检查覆盖所有原子，
计数含义没有把原子数冒作独立模型运行数。

J01 的 q witness：q 归一正、χ²<β²d、κ>0、
κ²+χ²/d=β²、q_i=p_iκ(t−Y_i)。
目标对 q 凸，penalty 的 χ² 导数为 1/(2κ)；
这些条件使每个坐标梯度为共同常数 t−1/κ，因此为全局最小 witness。
参考代码只验证已给有理数等式，0 root/sqrt，不暗中求出 q 再当训练标签。

## 5. 正常执行与保存

先逐字阅读本目录全部八文件和 freeze；外层 normal owner 校验 freeze SHA。
调用 RUN_FIXED_MENU.py，要求 fresh output 在源码树之外，
以隔离 Python -I -S -B 运行。运行器从已读/校验的源码 bytes 加载三个模块，
不是从当前工作目录寻找可替代 import。
外层 owner 限 wall 60 s、CPU 45 s、memory 768 MiB、每文件 4 MiB、输出合计 12 MiB。

运行器保存 RESULT 的全部 case law、独立 law、全部 124 谓词、source before/after、
cases_started/completed/current_case 和 partial_case_work_unknown。
内部科学异常、完整性错误、最终写入错误分别保留，不用最后错误覆盖原错误。
RESULT create-only、fsync、全文读回后才给 result_seal；
失败时 stdout 仍给有界结构化摘要。不能保证硬杀或完全不可写 stdout 后保存成功。

运行器只写一个最多 4 MiB 的科学 RESULT；
stdout/stderr 与外层 owner 回执由正常 owner 单独保留并计入总预算。
先前源变更/科学失败不得重写成同一菜单的成功；后继修正需新版本。

## 6. 本包不承担的资格

它没有证明 continuous Brownian bridge 的数值积分精度；
没有实际 HCSN 的同义 forward、multiple-boundary tie、FIFO/escape 或 400-state 全 law；
没有训练 critic、模型参数更新、encoder credit、native/HIA 编译或真实输出质量。
也没有完整闭域 viscosity convergence 或参数化 first-passage 二阶导。
这些是明确剩余前提，不以有限菜单通过回填。

