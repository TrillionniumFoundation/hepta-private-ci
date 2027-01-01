# 固定案例及纸面锚 V1

所有案例在首次执行前冻结；本稿没有计算或构造任何运行值。q_fixtures.py 是唯一候选 fixture 作者源；q_anchors.py 是独立手算锚。Q=2^q，分母统一为 2Q²。下表向量按原 o0、o1、… 顺序列出，不能排序重标。

## 1. 十个直接正例

| ID | N,Y;q,r | a | c | s | 基础分子 | 改进分子 | 精确整段最小值 |
|---|---|---|---|---|---|---|---|
| F_P01 | 1,1;1,0 | 4 | 4 | 8 | 4 | 8 | 1 |
| F_P02 | 1,2;2,2 | (4,12) | (4,12) | (8,24) | (4,12) | (8,24) | (1/4,3/4) |
| F_P03 | 2,2;1,0 | (4,0) | (4,0) | (0,8) | (4,0) | (4,0) | (1/2,0) |
| F_P04 | 2,2;2,0 | (0,16) | (0,16) | (16,16) | (0,16) | (0,16) | (0,3/4) |
| F_P05 | 1,2;2,1 | (0,16) | (16,0) | (16,16) | (0,0) | (0,0) | (0,0) |
| F_P06 | 2,3;2,0 | (4,12,0) | (4,12,0) | (8,24,0) | (4,12,0) | (8,24,0) | (1/4,3/4,0) |
| F_P07 | 1,1;61,0 | 2^122 | 2^122 | 2^123 | 2^122 | 2^123 | 1 |
| F_P08 | 2,2;3,1 | (1,63) | (1,63) | (2,126) | (1,63) | (2,126) | (1/64,63/64) |
| F_P09 | 4,4;4,3 | (64,64,64,64) | 同左 | (128,128,128,128) | (64,64,64,64) | (128,128,128,128) | 四项1/4 |
| F_P10 | 1,2;3,0 | (16,48) | (48,16) | (64,64) | (16,16) | (32,32) | (1/4,1/4) |

F_P03 第一个分支为 1−2α+2α²，α=1/2 处为 1/2；第二个仅内点正。F_P04 第一个为 α(1−α)，第二个为 1−α+α²，在中点为 3/4；保守改进 floor 仅为 1/2，不能硬写成精确最小值。F_P05 是左出生/右消失。F_P06 包含全零观察。F_P07 达到 q=61 及 s=2^123，记录最大整数位数应为 124。F_P08 保留稀有的 1/64 观察。F_P09 用全 4×4×4 结构、非零双端变化、上游声明身份和 r=3。F_P10 的两观察是相反方向的线性函数，原分支身份必须保留。

所有正例仍只描述给定 affine 有理模型，不是观测到的物理 kernel。F_P09 的两个上游身份是显式合成字符串的 SHA，不构造来源认证。

## 2. 十八个直接首拒

| ID | 唯一改动/入口 | 真实首拒 | attempts/completed |
|---|---|---|---|
| F_R01 | spec=None | FLOOR_SPEC_TYPE | 1/1 |
| F_R02 | q=True | FLOOR_PROFILE_Q | 2/2 |
| F_R03 | q=61,r=1 | FLOOR_PROFILE_BITS | 4/4 |
| F_R04 | base belief空tuple | FLOOR_STATE_COUNT | 7/7 |
| F_R05 | labels变list | FLOOR_OUTCOME_TUPLE | 8/8 |
| F_R06 | 两label同名 | FLOOR_DUPLICATE_OUTCOME | 12/12 |
| F_R07 | end=None | FLOOR_ENDPOINT_TYPE | 42/42 |
| F_R08 | kernel中轴长度2但N1 | FLOOR_KERNEL_SHAPE | 36/36 |
| F_R09 | count=True | FLOOR_COUNT_RANGE | 31/31 |
| F_R10 | count=−1 | FLOOR_COUNT_RANGE | 31/31 |
| F_R11 | count=2^128 | FLOOR_COUNT_RANGE | 31/31 |
| F_R12 | Q2 belief=(2,1) | FLOOR_ROW_SUM，第二项超剩余 | 36/36 |
| F_R13 | Q2 belief=(1,) | FLOOR_ROW_SUM，最终余量非零 | 34/34 |
| F_R14 | output digest全0 | FLOOR_GENERATION_DIGEST | 18/18 |
| F_R15 | operation_limit=1 | WORK_LIMIT | 2/1 |
| F_R16 | deadline_ns=0 | BridgeDeadline/DEADLINE | 1/0 |
| F_R17 | operation_limit=0 | 顶层 ValueError，原完整message | null |
| F_R18 | deadline_ns=True | Work构造 TypeError，原完整message | null |

F_R11 不覆盖内部乘法溢出门；F_R16 不覆盖晚到 deadline。异常 args、message、code、traceback、Work 或 null 都必须原样保存，不将任意异常认作预期拒绝。

## 3. 七个桥调用

A_P01 使用 F_P02 的计数网格合成完整原 QuantizedBridge，q2/r2，实际 adapter work=124。A_P02 使用 F_P09 全结构，q4/r3，work=1439。两个输入含真实名义类、完整 Fraction b/K/db/dK/C/dC、两端网格、errors/bounds、身份、bytes chunks 与合成零 work；其解释仅是合成输入。两个返回的请求都由独立 checker 分析，不调用 floor 第二次。

| ID | 相对 A_P01 的唯一改动 | 首拒 | work |
|---|---|---|---|
| A_R01 | backend b=(1/2,) | FLOOR_BACKEND_ENDPOINT_MISMATCH | 90/90 |
| A_R02 | 首个 dK=1/4 | FLOOR_BACKEND_ENDPOINT_MISMATCH | 109/109 |
| A_R03 | radius=1/3 | FLOOR_BACKEND_RADIUS_MISMATCH | 75/75 |
| A_R04 | backend b=(1/3,) | FLOOR_BACKEND_GRID_DENOMINATOR | 81/81 |
| A_R05 | source_identity=None | FLOOR_BRIDGE_IDENTITY_REQUIRED | 5/5 |

A_R04 在端点不等前先因分母不能整除 Q 拒绝；不能重命名成端点一致性覆盖。

## 4. 独立参考的计算设计

给 α=p/d，先算观察行边缘 L_e(i,y)=Σ_j K_e(i,j,y)。直接展开
N_y(p,d)=Σ_i[(d−p)B0_i+pB1_i][(d−p)L0(i,y)+pL1(i,y)]。
其真实概率分母 d²Q²。取 p/d=0、1/4、1/2、3/4、1 五节点。
a=N(0,1)，c=N(1,1)，s=N(1,2)−a−c；再核所有五节点恰等 (d−p)²a+p(d−p)s+p²c，以及每个节点 Σ_y N_y=d²Q²。

这条路线先边缘化并插值，不复用候选四类项的 i,j 累加循环或 Work。对 D=a−s+c>0 且 0<2a−s<2D 的分支，内点最小值为 [4aD−(2a−s)²]/(4DQ²)；其它情况端点中取小。取端点与这个可行顶点的最小值，严格核改进 floor 不超过它。闭段正性与 a,c>0 等价，单独核支持标签。

12 个成功输入各做一次该分析，共 60 个完整观察向量节点、27 个二次分支、135 个逐分支节点恒等式。23 个拒绝只读原输入、异常及工作账，没有参考“修好”输入或补跑候选。

既不把 10 条/12 条手算锚当总体数学证明，也不把此固定覆盖写成一般自然数据或端点量化真实性证明。完整数学范围沿原已独立审阅 floor theorem/core。
