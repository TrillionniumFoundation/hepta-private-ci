# HCSN interval Phase B 独立静态审阅

## 范围与结论

完整只读审阅了 source-v1/bounds.py、export_tables.py、outer.py、PINS.json、SOURCE_MANIFEST.json、实际协议 PROTOCOL.md，以及 HCSN_BLOCK_GAIN_PROOF_02.zh-CN.md 和 HCSN_COMMON_NORM_ASYNC_01.zh-CN.md。没有 import 这些脚本、没有执行区间计算、没有重建模型、forward、fit、生成任务或读取 receiver fresh 输出。

在声明的连续 Bernoulli、精确实数常量、概率单纯形、固定版本和同步无陈旧消息范围内，未发现会使所列 M2 证书错误接受的阻断性数学错误。此结论是静态推导审阅，不是 Phase B 运行结果；不预告12个案例会通过，也不证明实际 FP32 部署。

身份：

- SOURCE_MANIFEST.json 的实际文件 SHA256：162cff4d122cabac9cb8635c7e4c79a7cde4287b6d35eccbdd3a758344b4006d。
- manifest列出 bounds.py=83ab9de05e304a4caec5caf295055265643455539c2c4a61c5b98ec3c5d8f0ba，export_tables.py=03001a323fce30bcd903cefb250c21be465ea60ffaee6ce57e56b818478864ce，outer.py=13ef20d3e00918ea8d9323d8595355ce7a75640916113c22682f692ef82daca0，PINS.json=57d92c1b133775707c1025b072802707171aba5ab95bd051f9f0c0fc238090ec，PROTOCOL.md=d17a70cd04d3190f4951925a2cfec1bd3d663ed6eda555b7096bbb7d502917ee。
- Phase A TABLES.json 的实际文件元数据 SHA256 已独立核对为536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79，24,535B。本审阅没有重新运行Phase A或逐个计算table数值。
- block proof实际 SHA256=d9cc51662e1c80b9879bc977fa5c2e7a46b3c0460e91033e1d5396a1e606c383；common norm实际 SHA256=0fffa2d720e1a480c00999d04f2b83476b3e5413fc7846791d0bfebd32bf640b。

## 1. 指数与 Bernoulli 包络

对正x缩放到a∈(0,1/2]后，24阶Taylor部分和是下界。第25项之后的相邻项比最多为a/26，所以 next_term/(1−a/26) 是合法的正尾项上界。down/up分别使用整数floor/ceil至2^-512格点；正区间逐次平方保持序，逐步向外舍入仍覆盖真值。负参数先取正参数区间，再倒数交换端点并向外舍入，方向正确；x=0精确为1。

|x|≤256、N=24和512位精度是预声明选择，不是运行后调参。对该参数上限，exp(−256)仍远大于2^-512，因此倒数分支的严格正下界不会单纯因为这个网格归零。若实现遇到无法维持正序的值，会明确失败而不是补一个浮点小数。

B(z)=z/(exp(z)−1)严格递减，−1≤B′≤0。正z时分母上界给B下界、分母下界给B上界；负z时代码变为(−z)/(1−exp(z))，端点方向仍正确。无法将极小参数的指数区间与1分开时，[1−z,1]（0<z<1）与[1,1−z]（z<0）均由该导数界成立。0单独处理，没有0/0容忍分支。

整数位数限制是程序中checked值的拒绝界和运行计数，不能据此额外宣称所有Python中间分配或CPU时间已有形式化上界；本协议也没有建立这种系统资源证明。

## 2. 位值解释、rates与局部常数

binary32解码对normal、subnormal、符号与指数的Fraction表达正确，并拒绝NaN/Infinity。它将负零与正零看作相同实数，这与当前实数参考范围一致，不能被说成保留全部IEEE754执行语义。

up/down端点使用B递减性的方向正确。最高active格的up随后置零；正相邻边最小值排除该不存在的边及离开active域的down0，而lambda包含所有active列的总退出率上界。down0仍保留在lambda内，和生成矩阵定义一致。

在TV=半L1下，原proof先有||Q′||1≤2D/(dxX)，再由f′=−1ᵀR′得到半||A′||1≤||R′||1。因此beta=2hD/(dxX)没有漏掉所需的TV因子。外层30tanh(raw/30)的实数Lipschitz常数≤1，不能另乘或另除30。

beta取导出的真实bit常量计算，代码只记录它是否等于理想十进制1/325，没有直接替换成该理想值。

## 3. cR与epsilon

非负、列次随机的Neumann展开给任意active输入/输出之间的邻接路径下界。最短路径长度d≤25，theta=h*rmin/(1+h*lambda)∈(0,1)，故统一下界cR=theta^25/(1+h*lambda)成立。

真正扩展矩阵的两步active行分别是R1R0、R1r和r。固定reset在坐标7有1/2，且r精确非负、总和为1，所以同一active行对全部输入列的共同下界确实为min(1/2,cR,26*cR²)。这里是一个共同单行质量，不是把每个不相同的列最小值随意相加。epsilon可能非常小，不能由存在性推断实际混合速度。

## 4. C与M2结论

Cij=max(Fwij)−min(Fwij)是零质量状态差的真实实数TV线性增益；没有误加或漏掉2。代码在Fraction上计算原binary32表所表示的实数线性映射，不证明BLAS/FP32的同一个全域界。

C非负；d=maxdiag(C)≤rho(C)≤R=maxrowsum(C)。因此2beta*d+beta²*d²≥epsilon确实证明这个保守M2不是Schur，不能推出非线性真实模型或FP32发散。上界严格小于epsilon时v=ones成立。

允许的边仅有self与0/1→7，使C为下三角。下三角分支中q严格位于最大对角特征值和1之间；forward substitution的分母为正，所得v>0，且程序再逐行核验M2v≤qv。报告v的条件数是必要限制；很大的v比例不能隐藏成实用、尺度良好的证书。

全部12父体包括重复C时保留，而不是把重复矩阵计作独立证据。当前程序没有使用任务标签、fresh数据或重新选权重来改善通过率。

## 5. M2通过不等于异步共同范数通过

COMMON_NORM文件中的max/sup范数构造和beta/rho灵敏度放大正确；公平B与消息年龄D给B+D窗口的递推也成立。它仍要求同调度/同投递序列、完整初始历史、共同零质量域和实际有界B/D。

Phase B只判M2=(1−epsilon)I+2beta*C+beta²*C²。即使M2通过，也不能直接宣布rho=1−epsilon/2下的M*=rho*I+(beta/rho)*C通过。纯代数例子：epsilon=1/2、beta*c=21/100时，M2的q=9641/10000<1，但rho=3/4的共同范数q*=103/100>1。因此需要另外验证共同v和q*，再接实际调度合同。本反例是手工代数说明，不是新增数值实验或改动固定12父体。

真实FP32 residual通常不在零质量子空间，质量误差还可能累积并反馈至其他坐标。COMMON_NORM第4节已正确保留该缺口。当前区间程序没有证明rates近似、Thomas舍入、reset乘加、mass/positivity、实际不同通信策略的精度等价、在线拓扑变更或异步部署。

## 6. 执行与证据边界

source与外部table/receipt pins在前后重验、create-only输出、失败保留、单次outer过程及成本范围与协议一致。正常返回只能说明固定输入的这次区间资格完成；明确的not_schur也是完整结果。缺失结果、进程unknown或失败不能被改写成通过。

这份审查没有运行bounds、export或outer，没有更改其源码、参数、阈值、父体或研究门，不替代Phase B原执行、结果归档和独立数据复核。也不提供来源授权、模型采用、独立usefulness或PoUW收益证明。

