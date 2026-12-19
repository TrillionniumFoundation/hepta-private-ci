# Typed 初值 V2：消除强制模态交换不变性

状态：独立源码候选；未 AST/import、Torch、初始化、forward、backward、codec、区间求值或候选运行。
V1 四模块及已发布原件保持原字；本版只换 model 初始融合与 worker 的版本/架构绑定。
本页是对原合同 fafa1786d333438fdb7765fc7aa5c10f915070ce 的明确修订，未列部分逐字继承其科学和资源范围。

## 1. 原结构缺口与唯一结构修订

V1 先对四个768维表示做 masked mean，拼mask，再做16×772+bias投影。
因此全present时交换模态向量仍给相同h0；任意adapter参数不能解除该对称性。
这不声称冻结encoder实际产出反例向量，也不声称16个自然packet已经发生碰撞。

V2固定模态次序text/image/audio/video。每个m有独立可训练W_m∈R^{4×768}和b_m∈R^4：
\[
 h_0=\operatorname{concat}_{m=0}^3\{M_m\tanh(W_m e_m+b_m)\}\in\mathbb R^{16}. \tag{1}
\]
代码用同一adapter_w参数张量的四个不重叠block，形状(4,4,768)，bias(4,4)。
M_m是原0/1 mask；缺失模态的整个四维block为0，至少一个模态present。
mask仍按原接口另入policy/advance；没有target、ID、split或未观测innovation进入initial。
完整自然bank仍是四行unit768 F32LE和原mask；P/E producer不改。本cohort mask仍全1。
flow、head、policy、实际bytes反馈和codec、全树count/fee、surrogate、严格接受门全部保持原式。

## 2. 精确参数和输出预算

| 参数块 | V1 | V2 |
|---|---:|---:|
| 初始adapter | 16×772+16 = 12368 | 4×(4×768+4) = 12304 |
| flow | 32×44+32+16×32+16 = 1968 | 1968 |
| policy | 5×22+5 = 115 | 115 |
| 四heads | (16448+3072+16000+12288)×17 = 812736 | 812736 |
| 总参数 | 827187 | 827123 |
| 一份F32LE checkpoint | 3308748 B | 3308492 B |
| 17份checkpoint | 56248716 B | 56244364 B |

少64参数、每份少256 B、17份少4352 B；其余按原逐文件cap计。
checkpoint布局增加initial_fusion身份；仍含static_output_feedback，不能仅按参数文件SHA决定arm语义。
原96MiB总输出/512KiB final reserve不变；每checkpoint的动态cap随PARAMETERS减少。
原600s whole、480/481 CPU、单核、1GiB父准入提案及worker remaining≤576不改。
四次小linear替代一次linear会改变dispatch/求和路径，参数较少不保证更快或原600s必完成。
224实际树/17024实际head/2016policy/16352叶、28严格batch/4oracle/16proposal/128代表媒体均不变。
16 surrogate graph的forward/backward仍另计；不能把实际head计数称为全部神经调用上界。

## 3. 初始化与四arm可比性

保留seed3126701、唯一显式CPU Generator、原初始化调用顺序。
adapter仍先抽原形状(16,772)的0.02*randn，再取每行前768列并按四个连续4行block重排。
最后四列共64个mask系数被丢弃，不是训练参数；这样后续flow/head的随机调用形状与顺序保持V1。
bias仍0，text EOS bias0.5，policy_w仍0，flow1观察列21:37仍0。
保留实际generator前后原字。没有调用旧V1作比较，也未宣称已观测F32逐字等价。
新fusion本身不同，V1与V2的h0、初始生成law或目标值不保证相同。

worker只初始化一次，再deepcopy成原四arm；只有static标记及既有proposal/接受规则按arm区分。
初始flow观察列为0使静态/反馈路径按原方案可比，worker仍要求四arm的实际初始Q32输入SHA完全相同。
该检查没有被弱化；若真实F32/codec路径产生差异则原门失败保因。
所有16 proposal（包括hold）仍完整保存，eval仍在全部训练后使用，不能挑seed/追加轮次。
新model/worker均记录FUSION身份；worker要求PARAMETERS=827123及精确FUSION字符串，源manifest外部固定。

## 4. 可证明消除的对称性

**命题1（理想实数结构）。** V2不再对模态交换强制不变：存在合法权重及单位输入，使交换text/image改变h0。
证明：取(e_1,e_2,e_3,e_4)、全1 mask。令W_0第一行取第一坐标，其余W和bias为0。
交换前h0第一坐标为tanh1，交换后为0，严格不同；权重均在原[−4,4]域。证毕。
结论是“并非所有参数都被迫相同”，不是“任意参数、每个实际数据对都已分离”。

这一例甚至可在原五动作整数行上区分：再令policy_w[0,0]=4，其余policy参数0。
交换后连续行均匀，largest-remainder给(4,3,3,3,3)。
交换前首logit>9/8，因为tanh1>1/2、tanh2>3/4；
exp(9/8)>Σ_{j=0}^4(9/8)^j/j!=300993/98304>3，故首概率>3/7。
于是floor(11p_0)≥4，最终首动作count≥5，与交换后不同。
这仍是理想实数/精确行构造，不是未经运行的Torch tanh/F32实现误差结论，也不是质量改善证明。

**命题2（压缩仍可别名）。** 任意固定W_m的rank≤4，故在R768中ker维数≥764。
取其中非零v并归一化，则单位向量v与−v都投到0，加入同bias/tanh/mask仍相同。
固定其它模态即可得不同原输入的相同h0；实际F32有限编码还可能引入别名。
这不声称特定真实encoder像集包含这些v，更不声称本16输入发生碰撞。
即使有限16个root key不同，也只给该有限support可逆，不给自然域充分性或后续16维history保真。

## 5. 值界与不得声称的类包含

V2删除一项强制对称性，但不是V1参数的零扩展；不能推出两个完整共享神经类的包含或最优值单调。
每个typed坐标仅先看一个模态，V1初始坐标可以先混合多个模态；下游相同不自动补成类包含。
同一V2版本内，原逐proposal严格门仍以完整新联合树评价共同reward，接受则只保证固定train目标严格增大。
固定generator的T16节点放松仍有效；它可用完整输出bytes而较实际16维状态更有信息，不能称可部署全局最优。
外层共享generator/encoder优化误差、有限数据到总体误差及真实费用仍各自未知。

若要给表示损失界，仍须原encoder fibre证明的共同信息/合法菜单/目标及逐条件joint误差条件。
在同R∈[−19/64,54/64]、宽D=73/64下，可沿既有
ε_path=1−Π(1−ε_k)及Ψ_1=δ_*+log(1+ε_path(expm1(D−δ_*)))，δ_*=min(δ,D)传播。
这里没有实测或填入ε_k、δ、fibre范围；cosine或无碰撞不能代替这些条件。
目标、费用、STOP/forced finish、无效UTF8正概率且q=0和Q32的双端2^-32补偿不变。

## 6. 最小实现与未来验收

新目录neural_media_worker_typed_v2保留同五文件名，source manifest精确绑定两新源和三原字源。
model仅布局/initial/初始化重排/身份改变；worker仅版本、架构检查和身份记录改变。
EXACT_DELTA.json记录逐段替换；逆替换已以纯文本逐字恢复V1，未AST或导入任何候选。
未来唯一完整门仍由ROOT在真实16原件、64自然encoder bank与资源就绪后选择，不自动执行V1或V2。
收件须核827123/17完整checkpoint、FUSION+static flag、全arm初始law相同、全部proposal/门和原总计数。
自然bank/current-transport失败历史不变；不会因结构修订将未完成输入标成可用。
没有新增trivial workflow、模型forward、codec、RNG、梯度或严格区间调用；代码编译与实际收益待正常门。

## 7. 固定来源

V1 model ba632fa504946c2a1f5d90898bc90dbe1fe1b085；worker2e63e87a3420cf9753f15137d477eae175240d0f。
复用codec7f2c83f45169bc53bdc63029402d00bc070f9ceb、tree15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16。
复用strict interval e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40；不得重新生成或改其None/false范围。
原合同fafa1786d333438fdb7765fc7aa5c10f915070ce；源绑定等价证明106b06dc946056dd982d64b6da2c2682882d7770。
本页更改只适用于独立V2，不追改该等价证明对V1实际masked-mean源码的描述。
