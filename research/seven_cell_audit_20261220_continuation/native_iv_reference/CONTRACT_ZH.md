# Separate-instrument IV：26-byte 参考合同

本包只规定有限输入上的精确算术与 ABI。不读取原噪声研究结果，不生成研究 seed 或评价标签，不把代数构造观察称作学习收益。旧22-byte设计及已封存 host IV 研究保持原字节；这里只新建可表达 W≠U 的合同。

## 1. 两个输入职责

一行是 `<iiiiHhhhh>`，依次 Hx,Hy,Zx,Zy,T,Ux,Uy,Wx,Wy，共26 bytes。H/Z是Q24状态，T是Q8时距，U是已知Q12实际drive，W是另外提供的Q12 instrument。0≤n≤512，T≤512，两状态欧氏范数≤2^27，U/W每坐标绝对值≤4096。

残差只能由实际drive形成：R=Z−H−16TU。矩投影只能使用instrument：

A=ΣT²W·Z，B=ΣT²(JW)·Z，C=−65536ΣTW·R，E=65536ΣT(JW)·R，Q=ΣT²||W||²。

J(x,y)=(−y,x)，因此 G=[[A,B],[−B,A]]，D=A²+B²，NL=AC−BE，NO=BC+AE。D>0时未投影Q8解是 NL/D、NO/D；D=0无更新。GᵀG=DI，有信息时谱条件数为1，小D仍意味着绝对反演增益大。矩残差的格点最优不等于自由前向损失最优。

量化 nearest，半格朝正无穷，然后投影到 L64..512、O−768..768。等价谓词2N≥(2k−1)D，找满足条件的最大部署整数k；全false则取盒下界。

## 2. 全输入域位宽

W与旧U的范数上界同为√2·2^12，R的界仍由实际U控制：||R||≤(8+√2)2^25。所有累加前缀均有：

- ||(A,B)||≤√2·2^66；D≤2^133可达，需134 magnitude bits。
- ||(C,E)||≤(8√2+2)2^71<2^75。
- 两分子的绝对积之和均≤(16+2√2)2^137<19·2^137<2^142。
- 2|N|<2^143，1537D<2^144，Q≤2^52。

这些joint界适用于W≠U。旧 |E|≤√2·2^74 紧界依赖(JU)·U=0，不能移用到(JW)·U。192位sign/magnitude足够，但不是最小理论位数；Python任意精度计算不构成HIA位宽验收。

W=U的合法512行边界保留：H=(2^27,0)，Z=(−2^27,0)，T512，U=W=(4096,4096)。它给 D=2^133、NL=−18·2^137、NO=2^138，投影[64,32]，证明原128位不够。

## 3. Buffer与零写入

f0(readbuf source, mutbuf output, mutbuf workspace)返回u32。source长度必须26n；workspace恰16 bytes `<QHhI>`，内容n/priorL/priorO/version1，prior也在部署盒；output恰240 bytes。成功时source/workspace仍只读。

所有frame检查先于output写入。非法返回0xffffffff；合法但A=B=0返回0；两者全部payload零写入。跨行抵消可使每行非零而A=B=0，不能使用旧OLS的“存在非零行”判定。candidate等于prior仍返回240，外层另判NoUpdate。夹具使用互不重叠的caller-owned payload，不宣称已验证任意物理alias。

| offset | 成功输出 |
|---:|---|
| 0..15 | `<IIHhI>` version1/status1/L/O/n |
| 16..47 | A：i64 sign + 12 little-endian u16 magnitude |
| 48..79 | B：同上 |
| 80..111 | C：同上 |
| 112..143 | E：同上 |
| 144..151 | Q，u64 |
| 152..175 | D，unsigned192 |
| 176..207 | NL，sign/magnitude |
| 208..239 | NO，sign/magnitude |

sign只能−1/0/+1；零magnitude必须sign0。新库/runtime/source pin独立，不能用旧80-byte LS decoder或旧22-byte source替代。

## 4. 独立检查职责

reference_iv.py用任意精度整数折叠矩，以阈值二分产生完整240-byte输出。fraction_oracle.py从物理单位构造design、instrument、residual，以普通Fraction高斯消元还原所有矩和部署参数；不导入整数参考、HIA或旧研究生成器。

fixture_cases.valid_cases()返回(name,rows9,prior2)；rejection_cases()返回(name,source_bytes,workspace_bytes,output_length)。fraction_oracle.observation_oracle(rows,prior,cost=None)返回(candidate_bytes_or_None,details)。固定数量见protocol.json。所有来源发布、外部pin固定后才构造并执行frame；native adapter应先真实调用native，再调用oracle，不能把host预计算矩当native输入。

## 5. 数值ABI不保证工具变量有效

W的数值范围不证明误差正交。在线CTRL若利用当前带噪H选择同次U，W=U可能无效。1D手算反例：真实h=0，u=η_H，z=δu/(1+δλ)，η_Z独立。真参数的测量残差e=(1+δλ)η_Z−η_H，所以E[u e]=−Var(η_H)。总体IV解为λ+(1+δλ)/δ²；δ=2、λ=.75时为1.375。这不是新实验。

T与选样mask进入加权矩；若依赖本次噪声、越阈值事件或reset选择，也可能破坏正交性。实际方法要另证条件均值/矩条件，记录W产生时点、可见信息、time/selection规则与reset边界。外部probe或滞后instrument只是可表达的候选，仍需相关性、排除条件和时间假设；不能默认用于任意用户轨迹。
