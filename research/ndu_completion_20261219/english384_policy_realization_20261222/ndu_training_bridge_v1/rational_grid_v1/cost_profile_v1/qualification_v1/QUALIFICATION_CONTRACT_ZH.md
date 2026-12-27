# 网格 profile：四次固定 solve 与一个 F=0 值核检查

状态：源码候选，尚未执行。首个增量包 2d99db74cad77d264c4c6eec25d686e67fb76693 原字不变。
本资格包继承其三个生产源码及四个手推输入；没有重跑 warm、原九例或任何旧数值入口。

## 固定范围

唯一资格入口：
runGridProfiledChecks(solveGridProfiledTraining, createGridProfiledTrainingProblem, createFlooredCvArithmetic, fixedCasesDocument)。

fixedCasesDocument 是原 PROPOSED_ANALYTIC_CASES.json 的完整原字 JSON。
四个输入的原 c、k0、r 参数来源和所有手推期望保持不变。
若前一检查失败，保留首错和已返回完整结果，不继续制造成功记录。

计划只有四次 solve：
非零 rho/cap/k0、r<0 no-op、r>0 但 active 负、L=0 的两成本线性目标。
第三例特别检查 active(eta=0)=-5/8 不能替代 no-op 0。
第四例从 q=(1/2,1/2) 出发，独立解析目标 H/4，预计一次更新到 (9/10,1/10)；该预期尚未执行确认。

L=0 与 F=0 都进入零曲率分支，但四个原输入没有 L>0/F=0 的实例。
为明确覆盖这个入口，固定一个单独的值核 probe，而不增加第五次 solve：
A=0,c=1,k0=0,l=1/10,n=1,mlo=mhi=L=B=Rg=cap=1,rho=1/4。
它只调用工厂、coordinates、evaluateJoint、completeProfile、linearOracle 各一次。
预期 r=3/4、C0=9/32、F=0、eta=1、value=15/32，gradient=(-9/32,3/4)。
该输入的 A=0/mlo>0 不是可实现的无偏梯度矩，明确仅是代数分支检查，不作为训练实例或校准证据。

## 独立检查

GRID_CHECK_MODEL.js 不调用生产模型或缓存函数。
它先从 q/eta 计算原 ideal 下降，再分别计算
(Rg+L*eta*B)*rho+L*rho²/2，
最后除以 k0+n*sum q_i*bar c_i。
这条核算路径与生产模块的有效 r/C0 cost-share 形式分开。

逐 active 返回核验完整 q/t/z/eta/H/C、样本及全轮成本、S/F、Delta/Psi、joint/profile 梯度、cap multiplier 和 N/2N gap。
外部初始输入与规范化原始/派生系数逐项接合。
解析 KKT 点或线性顶点给出的上界必须恰好达到预先列出的真值，不由求解器自身生成期望。

no-op 检查不把 baseline 的 t 描述冒充 active point。
r<=0 时必须有代数 no-op 记录、0 profile、0 trial、0 history。
r>0 而 active 最优负时，必须保留 exact_no_op 候选和已评价的负 active upper。
最终 decision、lower、upper 与真实已返回候选相连。

对任一被核验的 active 值，另取假设的正实际成本=报告上界/2：
Delta>=0 时，除以上界给更保守值；Delta<0 时方向反转。
这只是该不等式的精确代数检查，不是假造一条实际成本观测。

本固定四例最多一条搜索线。
第四例逐端点重算方向导数与值、gamma=1、标准步长、唯一 trial 来源、profile ID 和 cold cache 记录。
warm 命中机制没有改动，仍以已封源码原字继承；本固定集合不声称额外覆盖暖缓存命中。

## 计数与预算

沿用同一生产算术源码：
每个 solve 与值核 probe 各自最多 600000 次 rational/cmp、4000000 GCD、2048 reduced bits、4097 intermediate bits。
每个 solve 仍最多 8 updates / 12 bisections，原 history 默认/硬帽不变。

独立 checker 使用原 JOINT_CHECK_ARITHMETIC.js：
600000 operations、4000000 GCD、2048/4097 bits；断言上限仍 4000。
最多四个 solver meter、一个 probe meter、一个 checker meter：
总计量算术上限 3600000，总 GCD 上限 24000000；没有扩大任何原数值帽。
整个结果 JSON 上限保持 16777216 字节。

值核 probe 记录各阶段 attempts/returns；若失败，已返回的 baseline、coordinates、joint value、profile value、oracle 前缀全部保留。
四次 solve 的原对象先写入 results，再开始判断验证是否通过。
算术计量只覆盖各实现明确计费的有理构造/cmp/GCD，不冒称包含 JSON 或所有 CPU 原语。

最终 RESULT 与 EXECUTION 都须完整保存。
actual start/result 当前为空；首次失败不重跑，改源只能另封继任。

## 不在范围内

没有原参数更新、采样、舍入操作、typed export、Reader、风险或 NDU 重算。
没有检查统计覆盖、原 theta 的几何可行性、真正的成本正性或成本测量。
即使本资格通过，也只表明这四个有限问题和一个代数边界 probe 与独立真值相容。
不能把它写成实际 Q24 训练已完成或模型能力改善。
