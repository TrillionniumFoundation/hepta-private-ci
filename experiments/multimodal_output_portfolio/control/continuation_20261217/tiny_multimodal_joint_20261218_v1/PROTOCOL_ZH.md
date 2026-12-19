# Tiny 四模态字节反馈与共享 NDU 训练：冻结协议

准备状态：未运行、未 AST/导入/数值试算、0 H、0 Git refs，全部实际接受项为 false。这是独立新研究，不重放旧18-cell/19-artifact实验，不加载大模型，不修改profile、FSIZE、账户、路由或旧encoder guard。

## 可检验问题与范围

在已知有限联合生成law内，能否用样本score-gradient同时改进共享生成参数和反馈策略，并在同一生成器、相同两次生成预算下胜过忽略实际第一输出的最佳static？把联合输出错误替换成独立边缘是否会错排候选？

模型只训练ω∈[5/8,3/4]和p∈[1/4,3/4]两个随机neuron参数。ω由两次生成、全部四模态共享；p决定第二command对已收到Y1求补或保持。codec与XOR encoder固定，没有自由NN权重。循环模态pair固定，STOP未实现；不称已学习modality allocation、端到端encoder、自然媒体质量或foundation model。

初始四bit来自文本、PNG、PCM WAV、AVI真实bytes。16 contexts等权，external target T=XOR四fixture bit。command1来自实际解码后的四bit求XOR，并核到独立external target。四pair为text→image、image→audio、audio→video、video→text，每条路径只产生其中两件输出。

## 真实bytes与反馈

源码生成并保存8种唯一规范媒体：每模态bit0/1。文本是左右方向，PNG为32×32 RGB红块位置，WAV为1秒16kHz mono PCM16方波，AVI为真实RIFF/DIB、4帧/2fps/2秒红块运动。

初始化完整解析全部原件。PNG核signature/chunks/CRC/IHDR/filter/像素；WAV核PCM参数与过零率；AVI核RIFF/header/index/movi、四完整帧及位移。decoder明确只支持这8种有限规范bytes，不是通用媒体解析器。

每次生成实际复制完整payload bytes；接收端重新算完整SHA256并逐字等同到已严格解析原件，返回从该原件解析出的bit。这个exact-byte memoized decoder不接收latent coin或真T。policy的Y1只能来自接收payload的返回值；Y2同样emit→receive→decode后才评分。M1/M2 score计数也从实际收到bit与command重新计算，再核generator选择。

每轨迹有两次真实emit与两次有限接收decode；没有逐路径重跑通用PNG/WAV/AVI parser。初始化8次完整解析和之后逐次bytes身份解码分开记账。发送/接收流均用小端event编号、模态编号、长度及**完整payload**顺序增量SHA256；最终核流摘要、次数、字节量一致。不是仅训练末尾render几个示例。

原件保留8种全部独特bytes、每轮64cell×8pattern完整计数、每cell第一条完整路径、原PRNG状态、参数与流承诺。不保留262144条完整轨迹日志，不把摘要称为已独立读回全轨迹明文；不自动做另一轮重建/重跑。

## 冻结联合law

Y1以ω匹配command1。B~Bern(p)，command2在B=1时为1−Y1，否则为Y1。Y2以同一ω匹配command2。三次公开RNG对应M1、B、M2；每步generator均真正生成媒体bytes。

固定外部R=1[Y1=T]+1[Y2≠Y1]，η=ln2。于是R=M1+1[B=M2]，q=ωp+(1−ω)(1−p)，Z=(1−ω/2)(1−q/2)。最大化全局CE=−log2Z等价最小化这个联合partition，不能用独立head边缘替代。

共享score为Sω=k/ω−(2−k)/(1−ω)，k=M1+M2；Sp=B/p−(1−B)/(1−p)。样本梯度为E_hat[2^(−R)S]，两生成因子的导数都进入同一ω，不self-normalize。计数、Fraction梯度与更新均精确有理数。

## 固定工作量与误差门

起点(ω,p)=(5/8,1/2)，只跑4轮，seed28001、28002、28003、28004。每轮16context×4pair×1024=65536轨迹；总262144路径、786432次已返回randrange、524288次emit、524288次接收decode。每轮16个独特context各做4次初始decode，四轮共256次；一个context复用于4pair。

每轮先固定参数、完成全部采样，再用εω=1/8、εp=1/16、L=1。候选为box projection(θ−g_hat)，只有
m=−g_hat·d−εω|dω|−εp|dp|−||d||²/2>0
才commit，否则hold。参数分子/分母bit cap4096。不能因hold/失败/效果改seed、换样本、补第五轮或加大限额。

解析真梯度与真Z仅在候选/commit固定后审计，不参与选步。每轮同批未门控candidate真Z保留，但不拼成另一个四轮无门训练曲线。

Hessian无穷范数≤7/8，故L1有效；|W Sω|≤8、|W Sp|≤4。理想条件独立采样下两坐标四轮union≤16exp(−8)<0.006。固定分层输入可用独立有界变量Hoeffding，不要求总体同分布；实际PRNG不证明该独立假设。报告以有限Taylor和给出严格有理上界，另保实际四误差event，二者不混称。

## 同生成器比较与负对照

主要比较全部使用**相同最终ω、相同两次生成预算**：实际反馈p、两个static command2候选中的最佳者、当前两阶段菜单的完整history comparator。反馈固定额外policy fee κ=1/64，static fee0。费用预先规定，不从实际CPU拟合；它在本训练类内恒定，所以baseZ下降与固定费后CE上升等价。

设r=Z_feedback/Z_static；全域有效的净CE有理下界为(r≤1时1−r，否则2(1−r))−1/64，来自1/2<ln2<1。只在这个严格下界>0时接受；负结果也使用有效下界。float log2只做诊断。CPU、wall、RSS、实际codec次数/字节另按真实观测报告，不以这份toy fee冒充测量成本。

不同受限类的解析oracle单独列出：joint box55/128，static优化ω后29/64，固定ω=5/8的最佳p253/512，固定p=1/2的最佳ω15/32，当前菜单完整反馈25/64。它们未额外训练，也不混作同一最终ω的实测对照。shared box到full feedback尚有log2(11/10)的CE gap；不声称所有blocker已闭合。

冻结factorization反例在ω=p=3/4,T=0：真正联合(00,01,10,11)=(9,15,5,3)/32，真Z110/256；相同边缘独立重组错误Z119/256，同ω static116/256，因而错排胜负。这不是“所有factorized policy都差”的断言，也不是额外采样实验。

## 正常准入、资源、收件

源仅Python标准库；无torch/NumPy/PyAV安装、联网、外部weights/model/input refs。模型源码初始化，导出仅两份Fraction。普通Colab保持legacy-600s-32m-v1、timeout600，不声明新的物理memory/cgroup保证，不改任何现有RLIMIT，只记录。

科学门480秒，发布窗30秒；Python signal不保证原生调用精确硬秒点中断，外层provider真实终态仍是硬边界。单原件≤256KiB，原件合计≤768KiB，ZIP≤1MiB；正常收件对两artifact＋双logs＋原collect JSON独立合计≤2MiB。超限保原件并失败，不删除/截断成通过。

complete只表示4轮、计数、bytes流、source/time/输出门完成。synthetic_mechanism_accepted另要求两参数都实际改变、最终真Z严格下降、所有接受步真下降、同最终ω且fixed-fee净CE有理下界>0。complete=true/accepted=false是合法研究结果，不构成重试理由。自然模型接受项始终false。

同父普通source→plan→唯一execute→原ID terminal→立即collect；中间不做Git/聊天往返。仅允许原ID有限inspect，unknown不重发execute。owner核身份、正常CLI终态、完整收件和release，独立科学验收必须再看原件；外层exit0不能冒充科学通过。

## 未执行与待审范围

本包source-only，待另一agent独立全文peer及ROOT绑定真实发布commit/唯一RUN。没有实际codec生成/解码或训练。8媒体hash将在唯一真实执行后首次取得，不预造原件身份。原大模型worker及guard仍独立保留未准入。
