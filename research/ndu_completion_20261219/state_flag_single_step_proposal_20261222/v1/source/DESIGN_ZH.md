# 冻结 512 输入的一次 scalar-c 提案：SOURCE ONLY 实验设计

## 1. 问题、原件与本轮边界

本轮只验证一个可计算的策略改进下界能否变成真实 actor 的一次两元素权重编辑。对象是固定 7103/8207/9301 的 shared-credit STEP600、旧 512 条训练输入、原叶质量与费用表、每 input 的 CE5 再平均。CE 是明确的风险 profile，不替代一般递归 NDU；本轮不更新 encoder/body、critic、Adam 或任何其他参数。

每 seed 的起点都是原 c=0，每 seed 恰一个提案，允许提案为 0 并记录“不改”。新的连续 c∈[-32,32] profile 与旧整数 GRID 完全分开；不复用旧搜索赢家，不重写旧 c_accept=0，不新增 holdout，不根据 MNIST 或已知 edited 结果挑 c。三 seed 顺序、输入顺序、32 行批形、运行时和失败规则均在执行前固定。

实际只读依据：
- 原 stateflag source publication：420ad63edbf9f38dcf3e43ed33e345ef42c2b278。
- frozen_v2/SOURCE_FREEZE.json：7770 B，c1d593b6bcf00d420a4fe2a0e4e14d0bc7d2e8463a90a3c401016aa3276d3307。
- model.py：9383 B，a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891。
- state_flag_kernel.py：10836 B，8a0012afbe8a36fdcfc6194807a075aeb4c6b927bc53e73c265508ea184c60f2。
- state_flag_runner.py：11050 B，c102a5517a2c1b7f9a17e8178ebff7531284fd6569f31b4a3fe298066b31f956。
- state_flag_io.py：4617 B，017395ac5e4a4f7da09f6ea3dbfbd891d00364f89c8af94619c890ac0df5946f。
- 原 data.npz：101091 B，1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47。
- 新 q+ component 只用已审 4051 B、5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8 的原字节，绝不调用旧 midpoint helper。

INPUT_BINDINGS.private.json 从原 freeze 和三个 RESULT 的实际 JSON 字节提取10个输入与48个缓存分卷身份。本次只读 JSON 元数据及源码，尚未解码任何 NPZ。48件旧缓存共484370494 B，保持 ROG 原地；完整哈希、读取和选择性解码都计费，不复制全旧33点数据作新输入。

## 2. 缓存能做什么，实际权重验证还缺什么

只读取每个 BATCH 的12个既存字段：ids、quality、reward、physical_{p0,pt,pit}_probability、p0_logits_{0,1,2}、p0_actions_{0,1,2}。p0 前缀指 c=0 的 tag，不是另一个 token law。禁止读取或比较其他 c 的缓存值来调整提案。

这些字段足够重建完整固定树的 P*、回报、梯度及连续倾斜参照；它们不含 tree[x0,xt,xi] 的96维特征。故不能仅把缓存 logits 加 c，就声称实际 alpha/beta 已验证。执行阶段需要每批一次原 body 重放，生成真实特征，再运行 baseline 与唯一提案的原 actor；不重复旧33点。

原 actor 为 ((x-mean)/scale)@alpha+beta；index90=used_T、列2=I。仅复制修改 alpha[90,2]+=c·scale[90]、beta[2]+=c·mean[90]。实数算术只在 post-T 增加 I logit；root/post-I 理想不动，但 F64 取消/批乘舍入可能有漂移，必须全量保存。旧 edit_from_original 拒绝非 GRID c，本轮独立新函数实现连续域，旧 helper 和旧参数文件不改。

重放 baseline 的三族 physical 概率、三族 actor 概率与 logits、quality、reward 必须与旧 c=0 对应字段逐位一致；否则停止，不重新定义参照、不调容差。baseline 检查说明固定批形复现，不证明所有可能批形一致。实际 actor 与另算 audited logits.softmax 必须逐位相同；两者的 Linear MAC 分别收费。

## 3. 声明的连续参照与真实目标分开

将每个原 F64 概率向量视作精确 binary64 ratio，再独立除以其正总和，得到缓存 P*。令 h=(i,j) 为 T-prefix，w_h=P*(i,root=T,j)，r_h=P*(I|h)。其余节点冻结。定义连续参照

\[
r_h(c)=\frac{r_h e^c}{1-r_h+r_h e^c}.
\]

这是以实际保存 P* 为起点的条件 odds tilt；不是声称原 F64 logit 程序在任意 c 精确实现它。r=0/1 直接保持0/1。实际两元素编辑后的 P* 与该参照的差稍后独立计入接受门。起点二者相同，避免把 softmax 舍入误差藏入起点梯度。

叶 R 明确取旧 reward 的 F64 字值作为精确常数表，来源仍是原联合质量减完整路由费。不能在区间计算中悄悄改用重新舍入或另一价格。当前路线费用6080/9568/14496/11296/14496、系数5e-6保留；研究规划/评分成本另记，不偷加到旧叶目标，也不宣称免费。

每 input 记 A_h=exp(-5 R_T(h))、B_h=exp(-5 R_TI(h))、Δ_h=B_h-A_h，O为非T叶的完整指数矩。当前终端 TI 在给定 h 后确定；若将来增加随机 suffix，A/B 必须是完整条件指数矩，不能改成 exp(-5 E[R])。

\[
M_x(c)=O_x+\sum_h w_h[A_h+r_h(c)\Delta_h],\quad
C_x(c)=-\log M_x(c)/5,\quad
g=\frac1{512}\sum_x-\frac{\sum_h w_h r_h(1-r_h)\Delta_h}{5M_x(0)}.
\]

所有错 token 叶及额外 I 费用都进入该式。既不只看正确 token 条件优势，也不用固定 critic 的 OCE 均值替代跨输入平均 CE。

## 4. 从可计算曲率界只选一个步长

已有冻结理论给 C_x''≥-1/5。为避免在很小 T-prefix 质量下只产生无意义小步，本实验先声明一个更紧但仍保守的一侧界，不用试跑多个 c。

若严格梯度区间 [gL,gU] 跨0，提案直接 c=0。否则令 s 为其共同符号，k=min(|gL|,|gU|)>0，取固定一侧区间 I=[0,32] 或 [-32,0]。用 r^-、r^+ 包围该区间内各 sigmoid：

\[
m_x=O_x+\sum_h w_h[A_h+\Delta_h(r_h^-\ {\rm if}\ \Delta_h\ge0;\ r_h^+\ {\rm otherwise})]>0,
\quad u_h=\min(1/4,r_h^+,1-r_h^-),
\]
\[
L_x=\frac{\sum_h w_h|\Delta_h|u_h}{5m_x},\qquad
L=\frac1{512}\sum_x\min(1/5,L_x).
\]

因为 |r''|=r(1-r)|1-2r|≤u_h、M≥m_x，而 C''=((M'/M)^2-M''/M)/5，整个 I 上 C_x''≥-L_x。与全局界取较小上界仍合法；不依赖有限差分接近。Δ 符号若区间未分离，可直接用所有区间组合的下界计算 m_x，不能猜符号。

取已严格上包围的 L_U，t=min(32,k/L_U)，再向0取不超过 t 的 binary64 数；L_U=0时只按已证明的零上界取32。最终 c*=s·t_F64、只形成这一个提案。若 t_F64=0，记录无可表示非零提案，不提高精度或改规则。

\[
\overline C(c^*)-\overline C(0)\ge
{\rm LB}=k|c^*|-\tfrac12L_U(c^*)^2.
\]

LB以精确有理数保存。此界只对声明的冻结连续参照成立；不证明全神经模型最优，不对离散 q+ counts 求导，也不把有限步长称为全局 c 最优。

## 5. 数值误差门：固定整数区间，不以FD代替界

采用纯 Python 整数向外 dyadic 区间，固定分母2^160。每步加/减/乘/除均以 floor/ceil 包围；有理输入先精确上下取整，除数区间须严格正。区间过宽、非有限或正下界无法成立时拒绝提案；不在失败后增精度重跑。

exp 输入固定[-32,32]：除2^10后 |y|≤1/32，用0..48阶Taylor和对称余项界 2/(32^49·49!) 包围 exp(y)，再作10次正区间平方。这里 e^{|y|}<2，所有区间舍入均包含在传播中；host math.exp不作边界。
log 对两个正端点分别作 v·2^j、1≤v<2；以 z=(v-1)/(v+1)∈[0,1/3] 用128项 2Σ_{i=0}^{127}z^{2i+1}/(2i+1)，余项≤2z^257/[257(1-z²)]。log2同式一次计算，负j保留区间方向。相关源须静审；这里不声称已经实现或资格通过。

g、L、LB及全部参照/实际P*/q+ CE都按此合同包围。g区间提供方向所需ε；一次FD接近不是误差界。库F64评分独立保存。每input按完整reward字值memoize指数，最多32个正确文本叶+5个错文本路由回报=37键；不假定TI跨旧token逐位相同。实际命中/整数操作/费用全记；固定上界不符则停止。

## 6. 从参照下界到实际P*/q+接受

baseline逐位重放后，参照在0恰等实际baseline P*。在c*用真实actor重建P*，不能用cached logits+c代替。逐叶比较实际质量p与参照区间[l,u]，取
D_x=min(1,½Σ max(|p-l|,|p-u|))，
这是TV上界，覆盖root/post-I取消误差及post-T偏移误差。physical/quality/reward变化不由D吸收，直接拒绝。

每input同一叶R须5 span<6。E=(728/5)平均D_x，给实际P*增益≥LB-E。q+全部counts/支持/Q^4总量成功后，其两个端点各有 B_x≤(728/5)(25/Q)，依赖续actor非法槽严格0；不满足结构不能私换26/Q继续。可保存实际路径alpha的更紧B；旧q52不参与此门。

传递下界 LB_q=LB-E-平均(B_x(0)+B_x(c*))。接受一个新研究profile编辑须同时满足：
1. 非零提案、LB>0、全部来源/参数/路径/费用门成功；
2. 完整512输入的参照CE增益区间下端≥LB；上端<LB为contradiction，夹住LB为unresolved，均不采用；
3. LB_q>0，独立实际P*与q+平均配对CE增益区间下端均>0；
4. 两法实际F64报告的平均CE增益也均>0；若方向不同，保留numerical-disagreement并不采用。

0为预声明阈值，无事后epsilon。所有负/零/不确定及逐input差完整保留。库分数不要求落入极窄理想区间；记录其相对区间最大差，不宣称正确舍入。通过只导出独立actor artifact，不部署、不覆盖原件、不修改旧c_accept。

## 7. 固定工作预算与实际收费

运行时为原 Python3.14.4/Torch2.14.0+cpu/NumPy2.3.5，CPU单线程、固定32行批、no_grad且所有参数requires_grad=False。原 RUNTIME.json 为7555 B/af63a277d4a8650bd5cf16424602a457dcde21d3c2797ecb021d4224814ac343；选定入口/native pins首末核对，不宣称全发行包闭包。

顺序：核48缓存和10输入→只读c=0字段并持久化三个proposal→依seed顺序每批一次body、baseline和唯一提案各一次原actor与一次logit审计→两法完整树与区间/浮点评分→导出候选actor、恢复原model全参数/缓冲身份。c*=0仍完成重复端点并明记其成本，不为保持预算伪造非零提案。

完整成功的预声明量：
- 1536个body输入展开，48次32行body调用；每input611872 MAC，共939835392；
- actor实际与额外logit审计各1536×2×120×288=106168320 MAC，合计1152172032 MAC；
- BP、optimizer、RNG、训练更新、GPU及新云模型请求均0；
- 48缓存NPZ各解码12选定成员；data和三组actor/generator/STEP600共10输入NPZ；总58文件解码。首末散列复读不解码；
- 两臂×两律×1536共6144指标行，P* exact叶983040、q+/P*支持对983040、共享质量叶491520；
- 每input21 physical+240 actor=261核；P*访问及q+逻辑请求各400896，930槽/input，1428480槽为未缓存上界；
- 编译表缓存键为(Q,完整原F64字节)，仅限同input；共享表不共享随机cell，本实验不采样；
- 153600个T-prefix用于梯度/曲率；最多56832个叶reward指数键+6个区间边界/提案指数；CE区间最多7680个（参照起点复用实际baseline P*）；
- 只比较0与各seed唯一c*，不重复旧33点、旧训练或新验证集。

建议复用已有Owner：900秒科学窗口+5秒leader清理+5秒后代收口、H960秒、CPU100%、2GiB、nice10；由正式源码冻结时绑定。当前没有提交执行。完整账包含来源hash/解码、区间整数操作、compiler、F64评分、body/actor/审计、日志/导出/seal的wall/CPU/MaxRSS；逻辑路由MAC与真实研究wall分开。unknown只观察原identity，失败不自动重跑。

## 8. 最小实现和产物

拟分组 interval_math.py（定长整数区间）、scalar_proposal.py（系数/唯一提案/下界）、validate_edit.py+runner（真实模型复制/actor/两律/费用）。复用已审路径重建/身份/Owner，不调用旧33点入口；每提交<500变更行。正式执行前root审阅、冻结、发布。

每seed保存PROPOSAL（g区间/L/方向/c hex/LB/原因），全部512输入的参照与实际P*/q+区间/F64分数，3072个arm×input的各节点完整counts与支持证据，48批实际新actor logits/probability、漂移/逐位差计数，标准actor完整字节及两元素old/new hex，原model首末身份。轴名和valid mask明确；未完成不冒充数值结果。

RESULT保留全部三seed正负结果、下界链、0提案/拒绝原因与成本，MANIFEST绑定每成员。旧quality/reward/physical通过固定48分卷引用，不复制484MB全部33点。新数组按自然批完整保存，预留1GiB；真实容量另计，不预填压缩率。仅本设计和输入元数据已写；尚无科学源码实现、NPZ读取、proposal数值、forward或接受结论。

可反驳情形包括baseline不复现、g符号不分离、曲率界过松、实际权重漂移吃掉LB、q+或数值门拒绝、一维共享编辑不足以改善质量。每种情形均保留原actor及全部证据，不称encoder训练、一般NDU全局优化或新域泛化。

