# R18 WeightCode 推导独立审阅

**在原文列明的实数、固定目标、固定表示和函数共轭前提下，五组核心推导成立，未发现实质数学错误。**
该结论不代表本次 Kaggle 已数值复现论文，也不把已发布测试转成新盲测。
本审阅没有导入 NumPy/WeightCode、加载权重、执行 update/forward 或提交 provider。
审阅开始时主代理报告 Kaggle v3 正在执行；其后的完成与正确性必须另由原回执、
完整输出和实际模型/数组身份判定。本文不采用任何该次模型输出。

被审 THEORY 的 SHA-256 是
`f603f2c792801a728f37a8c1d3a24038b4fafa59f877505b23010203db06cc71`。
全部 14 个输入身份见 INPUTS.json。SOURCE_MANIFEST.json 在纯代数检查前冻结，
SHA 为 `4cb291c68062f45ae7aa20fe4085b0c3ec81ae85e89a03464196a07927e59fc1`。

## 来源及核对范围

| 标记 | 原件 | 本次实际用途 |
| --- | --- | --- |
| P | [centroid_meanrow_floor.py](https://huggingface.co/datasets/Boom5426/WeightCode/blob/4c27541829737b8a4c438634d12792043409706d/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py)，6851 B，SHA `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320` | 逐行静态阅读；仅比对纯语法生成器 AST |
| F | [forward.py](https://huggingface.co/datasets/Boom5426/WeightCode/blob/4c27541829737b8a4c438634d12792043409706d/weights/instances/ncc5c260f/forward.py)，5919 B，SHA `ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0` | 计算图、dtype、掩码和 CHUNK |
| L | 同一 revision/instance 的 model_spec.json，SHA `817c54f5c87ad2fa362c900eb9c8dc4b578e73fd3997ee0655858e478b72b559` | 类索引、语法、布局和维度 |
| M | 同一公开发布中的 run.json/private.json，完整 SHA 见 INPUTS.json | 作者声明的经验行数和外部查询数；不作为本次实测 |
| R | 本地冻结 replay.py，SHA `7d60067acfb257ae8ec6308cd7cda5a44ac109c75d1e8ffc2c44fe34f1191939` | 只读检查有限位置保留的核验逻辑 |

主代理已经把导出时额外增加的终端换行恢复；本审阅读到的 P/F/L 均与原公开字节
身份一致。没有改写任何 upstream 或本轮实验源。原项目提交、原实验协议、V2/V3
运输调整也逐项绑定；原 freeze 仍记最初 Colab 计划，不被后续 Kaggle 身份悄悄覆盖。

## 1. 更新 J 行后的精确输出

假设至少两个输出类，所有所比较的 logits 为有限实数，更新前后非 J 列逐项相同。
令 O 为非 J 类集合，M=max(O 的 logits)，k 为 O 内达到 M 的最小索引。
O 内首索引赢家仍为 k。新全局赢家只可能是 J 或 k，因此

\[
a'=J\iff z'_J>M\quad\text{或}\quad(z'_J=M\land J<k).
\]

否则 a'=k。这是完全覆盖性的二者比较；不需要原赢家不是 J。
原赢家 a≠J 时 k=a，故保留的精确条件是 z'_J<M，或 z'_J=M 且 a<J。
原赢家为 J 时也直接用同一公式，不把原错误预测从分析中排除。

L 的实际索引为 WALK=0、LOOK=1、RUN=2、JUMP=3、TURN_LEFT=4、
TURN_RIGHT=5、END=6。因此和 primitive 的同分由 primitive 赢，和 TURN/END
的同分由 J 赢。这会影响零间隔和偏置端点，不能统一把等号算成保留。

对不含 jump token 的输入，P 的 embedding 行编辑不被查表读取，其他主体参数
不变；实数计算图逐层相同，非 J 输出行也不变。因此实数非 J logits 相同。
F 实际在 float64 做主体计算，最后转换 float32，且只按 PAD key 掩码做双向注意力。
它不是自回归解码。对机器数值，R 另在已记录旧测试的有标签位置检查非 J logits
是否逐项相同，并用旧 O 分数和新 J 分数重建赢家，再与实际新 argmax 比较；
两种差异都会使该有限核验失败。该检查不能扩大为所有命令/硬件的逐位等同性。

精确小检查覆盖 4914 个整数 logit 设置，其中 1638 次新 J 与非 J 最大值同分，
1080 次原赢家为 J，零分歧。该有限枚举只补充上述任意有限实数的证明。

旧总正确数相同不推出旧正确项全部保留：修复与破坏可抵销。逐 token 预测不变又
比行级 exact-match 保留更强。最终账目须从保留的 base/full 预测及 target 分别计算
修复、破坏、token 变化；R 保存了这些数组，因此可以只读核账，无须再做 forward。

## 2. 严格偏置区间与误差收缩

固定编辑后表示 h、所有非 J 列和 primitive 平均分数 μ(h)。目标 J 集 T 与保护集 P
均为非空有限集；每个 P 位置的目标 y 必须是非 J 列中的首索引赢家。
这个前提不可省略，因为只动 J 列无法改变 O 内次序。

T 上要求 J 严格领先，等价于对每个 h∈T 有
b>max(c≠J) z_c(h)−μ(h)。P 上要求 J 严格落后于 y，等价于
b<z_y(h)−μ(h)。把所有下界取最大、所有上界取最小，得到恰好 (A,B)。
所以存在同时适用的**严格**证书，当且仅当 A<B。不是每个满足 A<B 的问题
都会被公开规则 b=0.9 m_floor 解决；还须检查该规则实际产生的 b 是否在区间内。

A=B 不代表所有首索引可行解消失。可用实际七类构造：T 位置的三个 primitive
均为 0、TURN_LEFT 为 1；P 位置三个 primitive 为 (2,1,0)，其他竞争者很低。
此时 μ_T=0、μ_P=1、A=B=1。取 b=1，T 的 J=1 与 class 4 同分且先于它；
P 的 J=2 与 class 0 同分且后于它；两个目标都正确，但不存在严格间隔。
results.json 以 Fraction 精确核对了此边界。

### 浮点误差必须约束差值

令理想 J 分数为 μ+b，实际分数为 μ+b+ε_J，非 J 实际分数为 z_c+ε_c。
需要的是差值误差 ε_c−ε_J 的界，不能只给 J 行的误差却忽略竞争者。
若 T 上每个竞争者满足 |ε_c−ε_J|≤η_T(h)，而 P 上
|ε_y−ε_J|≤η_P(h)，则充分条件是

\[
A_\eta=\max_{h\in T}\big[\max_{c\ne J}z_c(h)-\mu(h)+\eta_T(h)\big]
<b<
B_\eta=\min_{h\in P}\big[z_y(h)-\mu(h)-\eta_P(h)\big].
\]

P 的 y 还须保持为实际非 J 首索引赢家；若其余列也有误差，这个顺序须另行保证。
若只有存储后的 J 行变化，在固定 h 下可用
|δwᵀh+δb|≤||δw||₂||h||₂+|δb|。若各列都有已证绝对误差界，
η_T 可取 η_J+max(c≠J)η_c，η_P 可取 η_J+η_y。

公开程序先对原 forward 的 float32 logits 转 float64 再求平均；最后安装的是
平均权重与偏置经参数应用后的行。平均已舍入 logits 与用平均行重新计算 logits
不必相同。因此原文的 η 必须涵盖存储、dot/加法、最终 float32 转换以及任何表示
差异。若 δb 的界依赖所选 b，则应对候选 b 核验，或给覆盖整个选择域的统一界。
本审阅没有导出该公开 Transformer 在任意输入上的全局 η，不能补一个任意 epsilon。

A_η<B_η 是上述误差包络的充分条件，未声称它对实际相关误差也是必要条件。
若偏置受预算、可表示数或其他 admission 约束，须再取 (A_η,B_η) 与可允许 b 集
的交；实数开区间非空本身不保证指定浮点格式存在可安装的内点。

## 3. primitive 子集的 floor 不是全部位置的 floor

P 实际在所有 jump-free 语法输入的 OUT 位置计算原赢家，再只保留原赢家属于
WALK/LOOK/RUN 的位置。TURN/END 赢家位置没有进入 m_floor。它也不是按保护
目标标签筛选这些语法位置；另一个 m_id 才使用经验标签，而且不决定最终 b。

| 位置 | 三个 primitive 分数 | 其他赢家 | 原 J | 新 J，b=0.9 |
| --- | --- | --- | --- | --- |
| 1 | (2,1,0) | 无更高者 | −4 | 1.9，仍由 WALK=2 赢 |
| 2 | (1,1,1) | END=1.1 | −4 | 1.9，错误超过 END |

只从位置 1 取 floor 得 1；位置 2 的真实保护上界只有 0.1。Fraction 检查与
实际 class 顺序一致。它反驳的是无额外条件的全位置保证，不是这个 checkpoint
已经观察到此类失败，也不是否定所有平均行编辑。

在理想算术下，对于被选入子集的位置，原 primitive 赢家至少达到三者平均，
故各间隔非负。m_floor>0 时，0.9 m_floor 留下至少 0.1 m_floor 的严格间隔。
m_floor=0 时没有严格余量；实际 class 顺序仍让 primitive 赢得与 J 的同分。
这个零点事实不替代浮点误差界，更不保护被排除的 TURN/END。

## 4. 均值点不能由三个端点确定

给定原文三个 ReLU 的 r(t)，直接展开得到

\[
r(t)=\begin{cases}
0,&t\le1,\\
t-1,&1\le t\le4/3,\\
1-t/2,&4/3\le t\le2,\\
0,&t\ge2.
\end{cases}
\]

因此 0、1、3 三个点上 r=0，均值 4/3 上 r=1/3。f 与 f+Mr 在已观察点一致，
在均值处差 M/3；不限制权重/函数范数时 M 可任意取值。这是一般非线性延拓的
不唯一性反例，不声称该公开 Transformer 就实现了这个函数，也不证明只能使用 BP。

若另有独立证明 h_* 与 Σπ_j h_j 的差在二范数下至多 ε_H，Σπ_j=1，
对**同一固定输出头**有

\[
\left|\big[(w_a-w_b)^T h_*+b_a-b_b\big]
-\sum_j\pi_j\big[(w_a-w_b)^T h_j+b_a-b_b\big]\right|
\le\|w_a-w_b\|_2\epsilon_H.
\]

偏置因权重和为 1 而抵消，再用 Cauchy–Schwarz。若讨论新 J 行，端点间隔也须
用这个新头定义，不能把旧 J 头的间隔直接代入。H 应包含固定上下文中所有相关
embedding 位置的联合作用。LayerNorm、attention 与 ReLU 的存在不自动给出 ε_H。
有限 primitive 样本的一致性也不能代替这个额外表示假设。

## 5. 程序坐标等变需要完整函数共轭

采用列向量记法。A 可逆，输入表示 e'=Ae，输出向量 w'_c=A^{-T}w_c，偏置相同。
关键前提是完整主体对相关输入域满足 H'(AU)=AH(U)，A 逐位置作用于 U。
该域必须包含原输入、全部参考/语法探针，以及把 jump 行换成均值后的输入，
不能只在三个 primitive 端点或已见轨迹上成立。位置 embedding、LayerNorm 等
也必须满足这个整体对应；任意 A 未必能在同一固定 Transformer 架构内实现。

在这些前提和理想实数运算下：

- 均值输入按 A 变换；均值输出行按 A^{-T} 变换。
- 全部探针 logits 相同；固定标签、类索引、语法顺序下，argmax、选取掩码、
  所有统计与 m_floor 相同，所以 b 相同。
- Δe'=AΔe，Δw'=A^{-T}Δw，Δb'=Δb。编辑后的模型仍功能对应。

原文因此可作为**实数构造规则**的条件等变命题。P 字面实现有 float32 转换，
round(Ae) 一般不等于 A round(e)；不能把理想等变直接称为任意硬件上的
NumPy 程序等变。浮点扰动还可能改变临界 argmax、mask 或 min 的选择。
同时，范数预算、分量稀疏度和机器支持域也未必在 A 下不变，admission 须另证。

直接复制未经变换的 Δe/Δw 没有此保证，除非另证明它们恰受 A/A^{-T} 不变。
独立训练模型通常也没有已经给出的完整函数共轭。HIA 可以承载已定义的变换和
证书检查，但不能从程序语法自动推断缺失的表示对应、目标标签或净收益。

## 6. 语法与完整构造成本

P 的每个 D（四个 primitive 加 turn）有六个带方向版本，另加四个裸 primitive。
去 jump 后是四个 D 和三个裸 primitive。每个 V 再产生原样、twice、thrice。
C 的单句、and 双句、after 双句由字符串连接一一产生，因此

| 集合 | V | S=3V | C=S+2S² |
| --- | ---: | ---: | ---: |
| 全语法 | 34 | 102 | 20910 |
| jump-free | 27 | 81 | 13203 |

差值 7707 包含裸 jump；排除它后 7706，按源顺序从索引 0 每八个取一个，
得到 ceil(7706/8)=964。纯字符串枚举确认全 C 无重复、最多 9 个单词，
与 BOS + 9 words + SEP + 48 OUT = 59 的布局吻合。每个含 jump 的 C 最多两个
S，除 jump 外至多还出现一种其他 primitive，因此参考构造总能选出一个未出现
的 WALK/LOOK/RUN。脚本按原选择顺序核对了所有 964 个参考构造。

964 行参考中有 899 条不同命令。重复仍会产生原程序所提交的 forward 工作，
但不是额外独立证据。语法 generator 的 AST、词表与公开原件完全相同；没有
执行它的 update/forward，也没有读取或评分模型测试数组。

程序源的逻辑 forward 提交为旧经验一次、参考命令一次、均值 embedding 命令一次、
13203 个 jump-free 命令按 2048 分块。故行数为 15131+|x_old|。作者 M 声明
64 行旧经验；若实际给入该 64 行，逻辑行数为 **15195**、程序调用 fwd **10 次**。
若每次调用直接使用 F 的 CHUNK=512 切分、没有外层额外切分/缓存，内部块数为
1+2+2+26=**31**。这些是条件源码计数；不是本审阅观察到的模型运行。

CHUNK 划分同一批行，不另制造样本；它的参数转换、分配和调度开销仍是真实成本。
M 的外部 queries_used=3 不覆盖这些内部计算。源码里的 a_hi/m_lo/asym/m_id
用于输出诊断，最终 bias 只取 m_floor；原冻结复现仍执行全部诊断，不能在此
版本偷偷删除它们再声称重放了相同程序。

全语法无标签探针也是构造可用的信息，不能把它描述成对所有输入完全未见。
本审阅没有计算它与论文测试行的具体交集，不虚构交集数或新泛化样本数。
构造重跑、原作者程序搜索、底座预训练与最终验证必须分别核账。即使后续固定
checkpoint 复现通过，它也只支持这个底座与此规则的局部安装能力，不闭合从零
训练、多域 foundation model、跨表示融合或普遍取代 BP 的结论。

## 本包结果与重现

results.json 记录全部 14 输入身份核对、4914 个 argmax 设置、严格区间边界、
两个反例和语法计数，全部通过。验证器只使用标准库与 Fraction，没有用数值模型
结果来修改规则。核账复现可在工作区根目录指定一个不存在的新结果文件：

```bash
python -B r18_weightcode_review/verify_algebra.py --output /absolute/path/new_algebra_results.json
```

这条命令只重做标量/字符串检查。论文复现必须另读主任务保留的实际 Kaggle
artifact 和 source/model/input identities；provider 的 COMPLETE 状态单独不足。
