# 自然四模态硬 codec 的逐坐标条件边界梯度

状态：纯数学与后续接口候选。没有调用模型、codec、随机数、oracle、资格或新数据；不修改已经发布的 objective/terminal/core。数学结论只用于固定 Gaussian 平滑的 proposal，实际接收门仍读取原硬 payload 的真实 CE/NDU。

## 1. 固定对象和两层目标

固定一个已可见输入、一个已生成的历史、缺失位置集合、全部可见原字、固定评分目标或事前声明的完整联合目标律ν、路径费用c。目标律不由本例未揭示目标反推，目标只进入生成后的评分。

把真正被codec消费的缺失输出坐标记为μ∈R^D。numeric坐标是head的tanh输出；missing文本位置只包含ASCII 33:127的94个logits。可见坐标及未消费logits不加噪声，bar恒为0。各坐标ε_j独立N(0,1)，σ_j>0事先固定且不随参数求导。现接口每模态共用一个σ是其特例。

令C把noisy numeric值先clip到[-1,1]，按既定量化/argmax生成合法整数输出，再以原规则评分。对某个目标y：
\[
G_y(C(x))=\frac18\sum_{m=0}^3q_m(C(x),y)+\frac12\min_m q_m(C(x),y),
\qquad 0\le G_y\le1.
\]
两种标量函数分别为
\[
F_G(x)=E_\nu G_Y(C(x)),\qquad
F_M(x)=E_\nu e^{-\eta(G_Y(C(x))-c)},\quad\eta=4.
\]
费用固定时F_G∈[0,1]，F_M∈[e^{η(c−1)},e^{ηc}]。本文分别处理其固定平滑
\[
\bar F(\mu)=E_\epsilon F(\mu+\sigma\odot\epsilon).
\]
它们不是硬codec的pathwise导数。当前proposal NDU把平滑叶质量均值送入固定C0；外部proposal CE使用平滑外部moments。两者不能互相替代。

本节先定义精确实数Gaussian与指定确定性量化器的数学问题。第8节单独处理literal F64和有限采样边界；不把数值实现自动提升为精确实数定理。


## 2. Gaussian score与antithetic原估计

有界可测F的Gaussian convolution对μ_j可微。把变量换为x，Gaussian密度对μ_j的导数可积；在μ紧邻域以Gaussian尾部作共同支配，得到
\[
\partial_{\mu_j}\bar F
=E\left[F(\mu+\sigma\epsilon)\frac{\epsilon_j}{\sigma_j}\right].
\]
两项使用同一目标律和费用的antithetic估计为
\[
g_j(\epsilon)=
\frac{F(\mu+\sigma\epsilon)-F(\mu-\sigma\epsilon)}
     {2\sigma_j}\epsilon_j.                         \tag{1}
\]
通过ε↦−ε，Eg_j=∂_j\bar F。F有界且Gaussian二阶矩有限，故g_j∈L²；这里不要求argmax或round可微。

设ξ=ε_{−j}。固定ξ，定义
\[
d_j^\pm(\xi)=\partial_{\mu_j}E_{\epsilon_j}
F(\mu_{-j}\pm\sigma_{-j}\xi,\mu_j+\sigma_j\epsilon_j).
\]
第二项对ε_j换元后符号抵消，因而
\[
g_j^{RB}(\xi)=\tfrac12(d_j^+(\xi)+d_j^-(\xi))
             =E[g_j\mid\epsilon_{-j}].              \tag{2}
\]
必须平均plus和minus两个条件分布；只条件化plus项不是(1)的条件期望。

全方差公式给
\[
E g_j^{RB}=\partial_j\bar F,\qquad
\operatorname{Var}(g_j^{RB})\le\operatorname{Var}(g_j).
\]
所以同一输出score向量的trace covariance和无偏估计的欧氏MSE不增。每个j使用不同条件σ代数，不能推出协方差矩阵的Loewner序，也不保证任意线性组合、经稠密head Jacobian变换后的参数梯度MSE不增。

后一限制是实质的。一般随机向量中，令独立标准Gaussian X,Y并令g=(X+Y,X+Y)。第一分量条件化Y、第二分量条件化X，得(Y,X)。各方差2→1，但协方差差矩阵为[[1,2],[2,1]]，有负特征值；方向(1,−1)原方差0、后方差2。这仅说明逐坐标条件期望的一般推论范围，不是本codec数据的数值断言。


## 3. Numeric坐标：有限阈值之和

固定全部其他缺失坐标后，让第j个标量的量化输出为k。把该合法整数替换后的完整联合评分记为F(k)。若量化器在递增阈值t_k处由k跳为k+1，则
\[
F(Q(x))=F(k_{\min})+\sum_k [F(k+1)-F(k)]\,1_{\{x>t_k\}}
\]
（阈值上采用哪个round-tie值不影响连续Gaussian积分）。因此
\[
d_j(\xi)=\sum_k [F(k+1)-F(k)]
 \frac{\phi((t_k-\mu_j)/\sigma_j)}{\sigma_j}.        \tag{3}
\]
有限求和逐项微分即得证明。clip的端点饱和已经包含在最小/最大输出区间，不再添加±1处的假跳跃或pathwise clip斜率。

对源码的理想实数clip+round解释，阈值与合法missing输出为：

| 模态 | 完整评分长度n_m | 评分span S | missing输出整数 | 相邻阈值与间距 |
|---|---:|---:|---|---|
| RGB image | 3072 | 255 | 0,…,255 | t_k=(k+1/2)/127.5−1；h=2/255 |
| PCM audio | 16000 | 65535 | −32767,…,32767 | t_k=(k+1/2)/32767；h=1/32767 |
| RGB video | 12288 | 255 | 0,…,255 | 同image |

image/video各255个阈值；audio共65534个阈值。以上n_m是全模态样本数，不是missing计数。输出格式/长度不变，可见原字不被条件替换。

### Audio的不对称端点

实际head/missing compose使用round(32767*x)，故missing输出不能为−32768。原WAV解码与目标允许−32768；可见复制位置也可保留该字。这不许可新估计器把−32768加入missing输出候选。评分仍使用S=65535，不能改成65534或32767。

对合法相邻输出k,k+1与目标y，
\[
|(k+1-y)^2-(k-y)^2|=|2(k-y)+1|\le2S-1.
\]
audio上界在k=32766、y=−32768处可达；下侧生成端点较窄不破坏这个上界。某missing目标为−32768时，本生成类不能完全复原该样本；估计器不能通过增加非法量化格隐藏这个表示限制。

## 4. 文本坐标：一个胜出阈值

固定其他93个同位置扰动logits及全部其他位置/模态。令b是其他93个中的胜出字符，a=max_{k≠j} noisy_logit_k，按旧argmax规则处理确定性并列。只改变第j个logit时：
\[
F=F(\mathrm{char}_j)1_{\{\mu_j+\sigma_j\epsilon_j>a\}}
 +F(\mathrm{char}_b)1_{\{\mu_j+\sigma_j\epsilon_j<a\}},
\]
从而
\[
d_j(\xi)=
 [F(\mathrm{char}_j)-F(\mathrm{char}_b)]
 \frac{\phi((a-\mu_j)/\sigma_j)}{\sigma_j}.          \tag{4}
\]
独立正方差Gaussian下随机并列概率为0；没有用softmax概率替代argmax。每个missing位置只允许原94个ASCII字符，输出长度/可见字节不变。

两份antithetic背景分别用+ξ、−ξ计算(3)或(4)，再取均值得到(2)。文本可对每份背景保留top1/top2：j不是top1时best_other为top1，否则是top2。94个合法字符的评分表可在该位置复用；这不改变条件分布。所有评分仍在生成之后访问目标，绝不把目标长度或字符送入推理controller。


## 5. 固定截断的严格尾误差

设numeric阈值等距h>0，δ=h/σ_j，L≥0，且所有背景满足|F(k+1)−F(k)|≤J。省去|z_k|>L的项，z_k=(t_k−μ_j)/σ_j。

正尾第一点z_0>L，利用φ在[0,∞)单调递减：
\[
\sum_{n\ge0}\phi(z_0+n\delta)
 \le\phi(z_0)+\delta^{-1}\int_{z_0}^{\infty}\phi(u)\,du
 \le\phi(L)+Q(L)/\delta ,
\]
Q(L)=∫_L^∞φ。负尾对称；有限真实阈值集是无穷格的子集。因此
\[
|d_j-d_{j,L}|
 \le\frac{2J}{\sigma_j}\left[\phi(L)+\frac{Q(L)}{\delta}\right]. \tag{5}
\]
同一上界也控制两份antithetic条件梯度的平均误差，不再多乘2。此界与μ的格点相位无关；不能漏掉每尾的首项φ(L)。

原numeric评分的一次整数增量满足
\[
|\Delta q_m|\le\frac{2S-1}{n_mS^2}.
\]
min对只改一个分量是1-Lipschitz，故
\[
|\Delta G|\le J_G:=\frac{5(2S-1)}{8n_mS^2}.        \tag{6}
\]
G∈[0,1]且费用c固定，均值定理给
\[
|\Delta e^{-\eta(G-c)}|
 \le\eta e^{\eta c}|\Delta G|,\qquad
 J_M=\eta e^{\eta c}J_G.                           \tag{7}
\]
固定归一联合目标律ν的平均仍满足同界。不能把Eν exp改成exp(Eν·)，也不能拆散四模态目标相关性。

这些是实数不等式。普通math.exp/erfc给φ、Q的浮点值不自动形成有向界；严格尾证据需要有效上包络。若实际机器阈值不等距而只证明最小间距h_min>0，可用δ_min=h_min/σ；未经核对不得沿用理想等距δ。


### 截断后不再直接继承无偏/方差支配

全阈值公式才是精确条件期望。固定截断通常有偏；(5)给偏差上界，不使其为0，也不保证截断后方差或MSE仍低于原估计。

若每坐标误差绝对值≤B_j，记B²=Σ_jB_j²，则Minkowski不等式给
\[
\sqrt{E\|g_L-\nabla\bar F\|^2}
 \le\sqrt{E\|g^{RB}-\nabla\bar F\|^2}+B.
\]
L、计算误差及工作上限须事先声明，不可看收益后改变而称同一次资格。

## 6. 精确quality表与原始输出职责

条件评分F(k)可从已经核对的合法整数输出、固定目标和原quality公式构造。numeric只更新该模态一个平方误差，其他误差和、其他三模态质量不变，再应用原sum/8+min/2。这样保留四模态耦合，没有使用soft MSE代理替代整数质量。

这张表是proposal反事实评分算术，不代表已逐项执行序列化/解码。若实现避免逐候选codec调用，须证明合法整数表与原canonical serialize/decode评分一致，并记录实际算术。真实候选接收仍完整compose、decode、visible check、exact_reward。

文本F(char)必须使用真实字节级edit_distance及固定归一分母，不能改成逐位置命中率。94字符表可复用；完整joint target law逐目标评分后加权。缓存必须绑定观察、目标律、背景全部整数值、费用、模态/位置和codec/source身份，不能仅凭对象id复用。

新方法不是免费计算。audio的全阈值数量尤其大；截断、反事实评分、φ/Q求值、拒绝、返回和最终真实候选成本均须另记。没有运行证据时，不声称速度或训练收益。


## 7. 接到现有C0/CE反向链的准确范围

对固定精确平滑叶均值，当前objective的链式法则给确定性的叶bar：
NDU使用quality bar；外部CE使用moment bar；另保留actor、innovation probability及C0 preference-state项。边界RB只替换terminal的Gaussian score估计，不删除这些链，不修改C0当前费用在反解外扣除的位置，也不新增时间步。

numeric bar仍是对head的tanh输出均值求导，旧head.pullback只再乘一次tanh斜率。文本bar是对原94消费logits求导，不再乘softmax或argmax导数。可见/不消费坐标保持0。随后仍走已声明的readout、20条full400carry、唯一initial和input反向接口。

但现有限MC实现把随机叶均值送进非线性C0和CE，再组合随机bar。即使每个叶梯度估计无偏，也不能推出这个完整plug-in梯度无偏。若叶cotangent与同一批noise相关，不能把它当固定系数提出条件期望。即使独立pilot能消除部分相关，也不使非线性cotangent的期望等于真实cotangent。

因此严格方差定理属于固定F_G或F_M的有效输出坐标，或事先固定线性组合的输出score。有限样本整图、head参数方向及实际接受收益只由后续固定资格/实验判定。真实硬输出评分与原CE门/保留baseline完全不动。

## 8. 理想Gaussian、真实codec与F64

本定理不更换最终hard量化输出集合或评分。它要求所用t_k确实是所定义确定性量化器的阈值；理想实数clip+round给第3节等距公式。完整integer quality表仍对应原实际hard评分，而不是连续质量代理。

当前实现另有normal生成、σ·ε、μ±σ·ε、127.5*(v+1)或32767*v等F64舍入。有限字PRNG也不是精确连续Gaussian。普通density计算同样有舍入。因此：
- 理想Gaussian下的同目标、无偏与variance定理，不自动成为literal IEEE程序的精确统计定理。
- 若要针对实际浮点单调量化函数作精确条件化，须另绑定其实际有效阈值、tie规则及Gaussian输入模型；可用有向阈值区间/密度界，但不能直接把名义等距阈值当机器阈值。
- 若仅实现普通F64名义边界求和，应标明它是同一理想平滑目标的数值近似，保留误差和失败，不声称严格outward或精确机器无偏。
- 全阈值与截断返回要分别标明；只有前者满足第2节精确Rao–Blackwell定理，后者还带第5节偏差界。

常数费用、σ、missing mask、合法输出域和目标律在该微分中固定。学习σ、改变clip/量化域或让目标参与controller都属于另一合同，不能搭便车使用本证明。

## 9. 本稿没有完成的工作

没有新的资格/训练、没有经验方差或收益测量、没有选择L/σ/K，没有对旧数据重新评分。当前贡献是对已知hard codec与已发布proposal接口的可实现条件梯度及误差合同。下一步应先冻结有限参考scorer、边界/目标/byte身份和实际工作上限，再执行独立小资格；不能以固定ε的hard sample FD验证Gaussian score。


## 10. 固定源码依据与本候选状态

本稿对照的自然 heads/media/quality 完整原包是 Git blob
d2769c55c84f8e894bbb2e45e9188d8932271b5b；其中 natural400_media.py
给出 consumed ASCII logits、numeric clip 后 compose 范围，neural_media_codecs.py
给出完整 edit-distance/MSE 与 joint_quality，memory_codec.py 给出 input-only
mask 与整数序列化合同。逐文件 SHA 与本候选声明见 SOURCE_PINS.json。

proposal 接口以 objective 候选不可变包
a4884beac9f1c74cf251cdc6086d9de1e2fed267 为据；根随后报告其已发布于
7a4855fd 前缀下 natural400_objective_bank_20261226/source_v1。
本稿不猜该提交的剩余字符，不重写已经发布的接口。

附属 boundary_counterfactual.py 是可调用的纯 Fraction 评分源：
输入已经准入的完整整数背景、固定目标、其他模态的 exact quality，输出逐合法整数
或字符的 exact quality 与 per-target net reward。它没有调用 Gaussian 密度、
模型、payload composition 或媒体 serialization；文本合法性检查确有两次 UTF-8
decode，工作字段单独标出。返回字段中的计数是列明的评分工作，不声称已计每条
Python/Fraction 原始指令。该源尚未 import、运行或数值资格；也尚未提供
带真实保存门、位长/总工作/时间限额的执行器。

只有原始样本、全部背景/目标身份、完整评分返回与拒绝成本都被后续有界执行器保存，
并通过先固定的小资格，才可把该源接到训练。当前不把代码存在或数学证明写成数值
通过，不自动安排执行。
