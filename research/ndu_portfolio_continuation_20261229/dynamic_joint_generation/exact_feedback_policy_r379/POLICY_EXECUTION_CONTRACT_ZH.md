# R378 零在线搜索选择器合同

状态：SOURCE_ONLY整数参考；未调用HIA、未运行策略速度benchmark。完整最优性及strict-gap证据见POLICY_OPTIMALITY_ZH.md与SAVED_POLICY_ORDER.json。

## 原选择不等于固定first-unfinished

progress_i编号0..3，1表示完成。完整保存表的两种优先序为：

- min(budget,remaining)=1：依次1,0,3,2，取首个未完成坐标；
- budget=remaining=2：依次0,1,2,3；
- budget=0、remaining=0或全部完成：STOP。

普通固定first-unfinished顺序0,1,2,3在原192记录中有15个反例，全部位于rank=1。例如progress=0000、budget=remaining=1时原严格最优是e1，不是e0；progress=1100时为e3，不是e2。

令mask从0到15，输出0表示STOP，i+1表示ei。rank=1整行是
[2,2,2,2,1,1,1,1,2,2,2,2,4,3,4,0]；
rank=2整行是
[1,1,1,1,1,1,1,1,2,2,2,2,3,3,4,0]。
两条优先序来自保存表，不是新拟合或更改原策略。

## 精确单字节编码

mask=8*progress0+4*progress1+2*progress2+progress3；
word=mask | (budget<<4) | (remaining<<6)。

budget和remaining的2-bit字段为3时无效。256个字节中144个有效，对应完整horizon=2状态。horizon=0的48状态是remaining=0子集，均STOP，因此两例192条记录没有冲突。context只允许0，须由宿主验证，本字节未编码context。

输出code0=STOP，1..4=e0..e3，255=INVALID。宿主收到255必须拒绝，不能把它当STOP。u64入口必须先拒绝word>255，不能静默截断高位；若枚举0..4095，256..4095全部应输出255。

PACKED_EXPECTED_256.jsonl以原保存表直接投影有效项，112个无效项给255。policy_reference.py是未执行的整数参考。Root负责HIA语法、Core版本、ops/blocks限制、refinement和native实际资格；本包不声称这些门已通过。

## 运行与复杂度

直接表payload是192 bytes，SHA256
f9c09f5e8de54386558b88c4c2cd1fe8aeeaf4b110b23f30dee775eff7dfd6f4。
数据结构头、键、校验和宿主状态不包含在192 bytes中。去重packed表示或两条优先序可以更紧，但本件不把Python对象总内存等同192 bytes。

对已身份绑定、固定宽度、完整有效状态，选择只需固定数量的整数比较/位操作或一次表索引，是结构上的O(1)。不必在线枚举四动作、生成32情景、调用risk/isqrt/H、训练或求导。至多两次CONTINUE后强制STOP，一条episode至多三次策略选择。没有测量延迟、吞吐或加速比。

CONTINUE后仍须生成原同事件联合输出、观察完整progress、递减budget/remaining并处理随机费用。顶点allocation不等于只运行一个模态：未分配坐标仍有原base成功概率。真实encoder如何取得充分状态、实际生成模型的时间和硬件费用，不由这个选择器消除。

原离线DP已执行316 backup、632 risk/isqrt、316 H inverse；R378完整Bernstein证明有独立离线代数成本，保全故障还导致明确第二次重复（owner约71.44秒）。保存投影和核验也有成本。不得把它们写成零成本，或将离线walltime换算成未测量的在线benchmark。

原fixture的fee/charge没有覆盖全部离线CPU与真实生成成本，故精确最优性只针对原目标。新增这些成本时必须重新证明决策排序与同目标比较，不能继续无条件使用旧表。

## 绑定与失败边界

执行前一次性绑定原kernel、profile、状态编码与冻结表；未知context、budget/horizon扩张、law或费用变化、错误progress观测均不继承资格。一个progress bit错误可能直接更换严格最优动作，且STOP值改变1/4；有限动作间隔不是一般encoder误差半径。

参考源码本身尚未运行。建议Root的下一资格只做256个u8输入的语义相等核对；如现有常规profile使用12-bit输入则核全4096输入。该有限功能资格不执行随机生成、风险求值或训练，也不能产生新的语义能力成绩。
