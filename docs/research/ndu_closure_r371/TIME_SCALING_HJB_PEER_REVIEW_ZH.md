# 离散 NDU 时钟与连续控制稿：独立全文复核

审阅对象：Git blob 13d46e874b60e7319b262849b52cc6f35913a376，10517 B，SHA256 36b64b3a2cda40393a76cebc7e7f6408c59e4490dd928e62a136d5e2479f60f6，197 行。已全文取回、逐式阅读并核身份。本文是条件数学和来源审查；没有运行新模型、候选、有限算例、采样、根求解、梯度、训练、H 或 provider。

## 1. 核验结论

式 (1)–(7) 的局部生成元、固定策略 BSDE 的 Lipschitz 界、有限共同值盒的单调/非扩张与稳定性、固定 h 的发散反例，以及两动作的严格逆转阈值均成立。没有发现阻断式代数错误。

其结论确为不同风险时钟产生不同连续控制目标，而非同一目标的数字精度变化。文中没有把原 delta=1 的终端训练、native 有限门或局部一致性冒充完整高维粘性解收敛。剩余适定性、边界、受控 law、encoder 与语义质量条件仍需独立实现和验证。

需要保留两个后继边界：固定 D 的二次 z driver 不能沿用平方根 driver 的仅 L2 终端 Lipschitz BSDE 结论；真实数值算子若要保持生成元一致性，其一步总误差必须是 o(Delta)，固定绝对 root 容差不能自动满足这一要求。

## 2. 隐式逆函数与局部生成元

rho>=|lambda|、Delta>0 给 h'_Delta(u)=1+Delta(rho+lambda tanh u)>=1。h_Delta 在整个实轴严格递增、两端无界且 h_Delta(0)=0，因此逆函数存在、为1-Lipschitz并不增大绝对值。这里不需要把 lambda 限定为正；所用下界已经覆盖其符号。

设 E[Y]=phi+Delta A+o(Delta)、Var(Y)=Delta C+o(Delta)，C=||sigma^T grad phi||^2>=0，且余项和全部系数在相应动作/状态紧集上一致。由于 h_Delta(phi)=phi+O(Delta)，逆函数稳定性直接给 u_Delta-phi=O(Delta)，从而 u_Delta趋向phi。将 h_Delta(u_Delta)=rhs 准确移项后除以Delta，得到稿中 -rho phi、-lambda logcosh phi、-beta(sqrt(1+C)-1) 三项，符号和因子没有遗漏。

对真实扩散，平方测试函数的生成元恒等式为 L(phi^2)-2phi Lphi=grad phi^T sigma sigma^T grad phi；联合 E[Y^2] 的展开恰给上述 C。这个量来自同一受控条件转移，不是把不同任务的边缘方差拼在一起。近似核须有非负概率、正确条件矩、足够尾控制；只给均值/协方差数值但容许不消失大跳，不足以支撑光滑局部生成元。

与动作 supremum 的交换要求同一动作集合上的一致余项，不能仅对每个固定动作分别取极限。若离散可行动作集合本身随Delta变化，需要额外的集合/选择收敛条件，不能默认为原文固定 A 的结论。控制参数 theta 在本一致性命题中固定；训练其变化仍需要完整 law/encoder/费用导数。

另加 exp(-kappa Delta) 继续折扣时，均值一阶项增加 -kappa phi，方差主阶 C 不变，所以线性贴现率再增加kappa。这个结论不允许把已经在rho中编码的同一费用或贴现再计算一次。

## 3. HJB、STOP 与固定策略 BSDE

对最大化问题，继续区要求 HJB残差为0，停止区 V=G 且继续残差<=0，因此 max(G-V, HJB)=0 的障碍符号正确。G不应再套一次h。终端、预算、必需输出、first-passage/reset/自主干预的边界仍是独立合同；纯扩散内部公式不自动处理这些事件。

固定已容许控制时，driver在y的 Lipschitz 常数可取rho+|lambda|，在z可取beta，因为 |tanh y|<=1、||z||/sqrt(1+||z||^2)<=1。固定控制与Brownian自然增广过滤、渐进可测性、终端L2、f(t,0,0)的L2和既有前向过程，是适用经典非反射BSDE结论的前提。它不等于最优控制存在，也不等于反射/跳跃/reset模型已经适定。

我重新打开并查看 Pardoux–Peng 作者原文第55、56、58页，含定理3.1的渐进可测、L2及一致Lipschitz条件；与本稿固定策略的调用范围相符。没有把论文用于声称我们的具体NDU生成元或动作逆转是其原有结论。来源：https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/papeng1.pdf 。

## 4. 单调性、稳定性和粘性解收敛的边界

对固定概率，风险偏导为 p_i[1-beta(Y_i-mu)/sqrt(1+v/Delta)]，beta W<=1 给非负且总和1。两组 continuation 在同一共同凸值盒内连线，沿线积分即给单调性和无穷范数1-Lipschitz。独立、固定的STOP与动作sup保持这些性质，前提是所有可行动作和策略的值确实受同一盒约束。

K=G0+TR0、beta(2K)<=1 时，所有常值比较均在该盒中，风险算子夹在上下常值之间。加Delta r后幅度至多增加Delta R0，h_Delta^{-1}不增绝对值，得到精确网格t_i、T终止下的 G0+(T-t_i)R0 反向归纳界。最后一步不是统一Delta时，可用真实步长逐步求和，不能默默延长预算时钟。

已阅读 Barles–Souganidis原文§2，(2.2)–(2.5)明确把算子单调、离散解统一界、带局部点/常值扰动的一致性以及比较原理作为完整前件。文中只建立共同值盒内的若干分量，并明确局部化、边界、插值和极限比较仍待闭合，范围正确。来源：https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf 。

尤其不能把“保存轨迹没离开盒”替代比较测试函数所需的全域算子单调。若后续使用截断或延拓把算子限制到盒内，须重新验证其测试函数局部化与边界一致性；本审阅不宣称该构造已经实现。

## 5. 两种风险时钟与严格动作逆转

将 D 风险项有理化后，除以Delta得 beta(Var(Y)/Delta)/(sqrt(1+Var(Y)/D)+1)。固定D>0时，分母趋向2，风险生成元确为 beta C/2；D=kappa Delta时则为 beta kappa(sqrt(1+C/kappa)-1)。rho/lambda仍按真实时钟缩放，不能被风险尺度替换。

固定h(u)=3u/2、常继续值1且运行收益/风险0，输出恒2/3，差商为-1/(3Delta)。该反例准确排除“仅更名dt就获得连续极限”，但没有否定原离散目标本身。

两动作例中，B下支撑是 sqrt(Delta)[(3/8)sqrt(Delta)-4/3]<0，上支撑>0；故 A=0属于同一支撑盒。共同W=8sqrt(Delta)/3，beta W<=2/3。B均值3Delta/8、方差16Delta/9。D=Delta的风险为Delta/3，净值Delta/24严格正。

D=1时，B净值负等价于 sqrt(1+16Delta/9)>1+3Delta/4。两边正，平方后得到5Delta/18>9Delta^2/16，恰为0<Delta<40/81。0<Delta<=1/4全部严格满足；Delta=0退化相等，Delta=40/81是另一零点且在菜单域外。对相同、在有关rhs范围可逆的严格递增h，顺序比较相对于h^{-1}(0)保持；本稿h_Delta(0)=0，所以可进一步把基准值写0。

/root/repository_audit_v3 另作了仅对这些明确式子的独立纸面窄核，确认A确在盒内、W界、阈值和两个边界；没有读取全稿或运行算例，不能扩大为其全文接受。

## 6. 不可自动迁移的BSDE结论

固定D的二次driver -beta|z|^2/2不是全局Lipschitz于z。仅有L2终端，不能沿用§3的适定性结论。这是后继合同边界，不是指控原稿已经作出了错误迁移。

取beta>0、rho=lambda=r=0、T>0、终端xi=-W_T^4。它属于L2，因为Gaussian具有有限八阶矩。若有有限Y0的连续解，dY=(beta/2)|Z|^2dt+Z dW。Itô公式给 M=exp(-beta Y) 为正局部鞅，故为超鞅，要求 E exp(-beta xi)<=exp(-beta Y0)<infinity。但 E exp(beta W_T^4)=infinity，矛盾。这个反例不用数值采样或求根；有界终端、指数矩等额外条件应按所用二次BSDE理论另立。

相反，平方根driver的z梯度全局有界，保持本稿的Lipschitz框架。风险时钟的选择因此既影响最优动作，也影响可直接调用的存在唯一性条件。

## 7. 真实数值一致性的最小误差合同

设精确一步算子T_Delta和实际数值算子T_hat_Delta在测试函数族上有 |T_hat-T|<=epsilon_Delta。要让差商具有同一极限，须 epsilon_Delta/Delta趋向0；固定绝对误差、或仅O(Delta)误差，不足以认证同一生成元。

若 h_Delta(uhat)-rhs 的真实残差有向外界eta_Delta，则 h'_Delta>=1 给 |uhat-u|<=eta_Delta。由此至少要求eta_Delta=o(Delta)，并同时控制矩、转移核、插值和偏好函数的误差。一个打印出的浮点residual不是该真实残差上界。

对两个非负方差v和vhat，risk_Delta在v上的斜率绝对值至多beta/2，故rhs误差可由 epsilon_mu+Delta epsilon_r+(beta/2)epsilon_v 控制。epsilon_mu=o(Delta)、epsilon_v=o(Delta)、epsilon_r=o(1)是一个充分的分项安排；再加逆求解/函数/参数误差。若数值方差为负并被截断，还须把截断差纳入界。

这些条件仅是后续实现验收合同。当前有限native/whole-curve结果没有被重新命名为这种随Delta一致的数值证书，36个预冻结精确算例也只能验证有限时钟代数与选择门，不证明完整神经扩散或粘性解收敛。

## 8. 可复用的统一尺度补充与下一验收边界

令 d_Delta=D_Delta/Delta，且Var(Y)/Delta有一致有限极限C。变换前风险率统一写成 beta d_Delta(sqrt(1+(Var(Y)/Delta)/d_Delta)-1)。d_Delta趋向有限正kappa时给稿中平方根族；趋向infinity时给beta C/2；趋向0时风险率趋向0，因为它不超过 beta sqrt(d_Delta Var(Y)/Delta)。因此风险尺度消失得比真实时钟更快时，极限风险项消失。这是同一有理化/上界的补充推论，不是另一个已运行菜单。

后续36个有限算例应保存固定Delta、精确两原子或矩合同、共同值盒、严格符号判据、同一h的排序以及全部失败。若使用非完全平方的有理Delta，原子含sqrt(Delta)，不能把其小数近似称为精确有理原子；可用精确矩和独立平方比较，或预冻结完全平方时钟。尚未收到该菜单源码/原件，本审阅不填任何实际PASS计数。

本次采用结论：当前原稿可作为声明范围内的条件理论采用；二次BSDE与数值o(Delta)边界应在后继实现合同保持。仍待真实条件联合law、完整状态、边界/约束、适当空间离散与误差界接合，不能仅从Merton类比或HIA数值运行推断已完成全模态训练与推理。
