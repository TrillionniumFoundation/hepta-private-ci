# Primitive 正确性、总切线与有限保存界

本文件是作者对独立新源码的纸面说明，非第三方代码准入。完整源未 import、未调用、未生成任何 graph。数字为固定结构的解析计数或编码上界，不是运行实测。

## 1. 不变域与完整历史树

固定原契约 c76f2cf94c78097c98bd444b81e77aac9eee6761 与最终全盒证明115b006ff244a1fc960443049a5fc3444a7d87e8在 provenance 原字保留。origin坐标位于[7/32,17/32]；A/B alpha坐标位于[3/32,13/32]、和1。每个atom更新是逐坐标凸组合，Reset回同theta origin，所以z/raw均在[0,1]^4。两请求初始raw不含theta1改动。

名义联合律的t位于[7/32,25/32]；两对概率分别为1/8+t/4与3/8-t/4，至少23/128。其值和归一式均由代码在未来调用时核验。这里不生成随机样本，而是构造四个共同atom的全部条件后继。

每个历史最多两次Flow与一次Reset。Flow rank=2n+k至少降2，Reset降1。所有边按独立history命名，故最大深度3，不合并相等数值。最坏两Flow耗6、Reset耗1、Stop耗1，恰8；每个决策节点仍至少保留一次Stop的资源。terminal Reset继续保存。

令T(n,k)为节点数。T(n,k)=1+1{k>0}T(n,k-1)+1{n>0}8T(n-1,k)，给(0,0),(0,1),(1,0),(1,1),(2,0),(2,1)依次1,2,9,26,73,282。Stop每节点1个，Reset在每条k=1分支首次发生，R(n,1)=1+8R(n-1,1)，故R(2,1)=73；Flow每个n>0节点有A/B两个，总52。原子208，非Stop边281=282-1。双请求564/814/146/104/416的紧计数来自完整树，而非对旧宽帽的事后截断。

Q4 own策略只选其中14节点/请求；完整树不因该策略而删减。该策略的可达分支与未选择节点都保存，不把own upper当全部动作optimal upper。

## 2. 原始依赖与三基方向

对每个固定history，origin/raw/alpha/t/p/child都由明确有理式产生。三方向依次theta1,theta2,theta3，条件于已固定的离散动作/atom，不对history标签或argmax求导。

origin的theta1方向是符号向量/32；raw0方向为0。alpha只有theta3方向，A/B取相反符号。law有当前z的间接导数与theta2/32直接项。转移的乘积微分为(1-alpha)dz+dalpha*(e-z)。Reset给dz=dorigin，draw保持进入Reset时的draw；不令origin导数detach，也不把Reset的raw重置成origin。quality为raw线性函数，方向是坐标方向平均。完整字段记录所有原操作数及对应总方向。

这是对有限有理多项式的形式微分；它不涉及浮点、硬decoder或统计估计。固定参数和历史下的总JVP可用于独立moment前向与scalar NDU reverse的直接law/Stop方向项。不能再把总JVP当局部partial重复沿物理父链累加。

## 3. 字长界

可调用参数的三个约分分母为d1,d2,d3<2^64，且|theta_j|≤1。任意z/raw和其三方向切线的分母都整除
R=(32*d1)*(32*d3)^2。
理由是origin至多引入32*d1；每个history至多两次Flow，每次alpha至多引入32*d3；对theta3求导减少一个theta3因子的次数而不引入新的未知分母。Reset重新使用同一origin，不会叠加额外Flow次数；raw只是前一状态或Flow输出的carry。

加入t、p及其方向后，所有参数依赖的有理量的分母均整除
D*=128*d2*R=2^22*d1*d2*d3^2<2^278。
这是统一可整除上界，不要求每个实际分母都相等。价格P、gamma等固定量的分母≤2000另计，显然小于该字长帽。

状态和概率绝对值≤1；|dz(theta1)|≤1/32，|dz(theta3)|≤2/32，theta2物理切线为0；law、quality方向也≤1。全部保存Fraction绝对值≤1。因此其约分分子绝对值不超过分母，≤278bits。源码512-bit保存门有明确余量。这个证明只覆盖primitive字段，不给下游risk根、value/adjoint有理数自动授权。

13个登记点的分母≤128，保守取每个di<2^8，故D*<2^54。它们是专门登记的较小输入，不把泛化的64-bit入口称为同一实际工作量。

## 4. 完整 JSON 纸面上界

按源码逐字段出现次数计数；共享tuple在JSON中重复出现，不能按Python对象去重后低估文件：

| 记录块 | Fraction出现数 |
|---|---:|
| 顶层参数与两请求 | 89 |
| 564节点基础字段，含visible_state重复部分：77/节点 | 43,428 |
| 564Stop：16/动作 | 9,024 |
| 146Reset：77/动作 | 11,242 |
| 104Flow（不含atoms）：97/动作 | 10,088 |
| 416atoms：48/atom | 19,968 |
| 合计 | 93,839 |

编码为具名q对象。由2^3<10，278-bit正整数少于93个十进制数字；含负号的分子至多94字符，分母至多93字符。因此每个q对象包括引号、逗号和键等保守≤200B。

固定非Fraction部分另计：每节点8192B，每Stop2048B，每Reset4096B，每Flow4096B，每atom4096B，顶层/请求/choices/node_order等合1MiB。这些是逐源码固定字段的上包络：各块键集有限，最长节点ID23字符、动作ID30字符，历史至多3事件，节点块含visible_state也远少于128字段；数值计数至多3位，枚举和说明文字为固定ASCII。内嵌子记录按对应独立块计，不重复减少任何开销。保守总非Fraction字节为9,551,872。

所以全部64-bit参数域的单graph JSON上界
93,839*200+9,551,872=28,319,672 <32MiB。
末尾LF包含在预留中。运行时仍会核完整实际长度，超帽拒绝，不能用纸面界掩盖代码或接口变化。

对登记13点，54bits给分子≤19字符、分母≤18字符，每个q对象≤50B；总界
93,839*50+9,551,872=14,243,822 <16MiB/graph。
若未来把13份完整graph全部保留，不依赖压缩，需至少按13*16MiB=208MiB的原始graph上界预算；一般64-bit入口的13份则最多按416MiB登记。任何另存value/roots/derivatives/negative mutations/source/H流均额外计算。这不能沿用旧32/64/96MiB整任务profile。

上述总字节不是运行内存界。Python Fraction/dict对象、递归深度、JSON编码时同时存在内存图与编码副本等必须由未来runner独立限界；本包不虚构CPU、AS或wall充分性。

## 5. 静态资格与后续可证伪检查

当前只允许解析AST、读写源码/JSON、计算文件SHA/长度、完整ZIP CRC/EOF核验；没有调用build_graph、graph_to_wire、canonical_graph_bytes，也没有生成合法或拒绝样本。

真正后续至少应：
1. 根完成源码review并给单独有限执行合同。
2. 一次每个登记theta生成完整图，保存所有图及拒绝前缀，核逻辑计数和byte帽；参数域外/类型错误应另外登记，不自动执行。
3. 独立保存reader核完整同一输入、所有父子/资源/clock/费用/Reset/概率与JVP等式，不导入本producer。
4. 风险/own/optimal/反向层分别给严格外包、全动作与自己的child来源，不能把本primitive正确性当作这些步骤通过。
5. 原Q1..Q8和N01..N12仍依c76登记；本模块只实现其中的物理前置。beta0、截断边界、随机post fee与actor alias不得隐含为已经完成。

没有任何actual、梯度准确率、运行速度或模型性能结论。
