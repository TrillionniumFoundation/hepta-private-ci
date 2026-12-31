# 固定 Q4 两坐标闭式 own 值与完整微分：独立纸面审阅

## 结论、版本与实际边界

最终结论为 **ADMIT_CONDITIONAL_PAPER_ORACLE**；在下述固定域内，未发现剩余数学 must-fix。审阅对象为根作者完整正文 Git d09c90fadf878ebe46fe1bc393bd2fce89837bb1，7795 B，SHA256 c6af9d5fcbcdac6b75d7a09d7227b0317d780af7c38a08679c487ac48c586987。直接父依据为完整契约 c76f2cf94c78097c98bd444b81e77aac9eee6761 与全盒正支持最终正文115b006ff244a1fc960443049a5fc3444a7d87e8。三件全文均已读取，完整原字和Git返回随本审阅保留。

这是固定合成 Q4 策略的代数 oracle 资格。没有运行图、数学函数、风险根、反向、FD、H、native或模型；没有数值一致 actual。本文不是我自己编写的 physical_model.py 的独立源码 peer，也不把此 oracle 当作完整最优策略、共享actor表示或真实媒体模型的证明。

父消息提及更早9517…稿已收窄验收措辞；本审阅没有取得其完整Git身份和原文，不声称独立审过该旧稿差分。最终 d09 的全部措辞直接按全文审阅。

## 1. 二坐标缩维合法，但不允许缩掉历史

两个请求的工作初态确有 T=A=a、I=V=b，A/B的同组alpha相等，四atom同组bits相等。逐次更新和同theta origin的Reset保持这两个等式；因此固定轨迹可用(a,b)核对实际四坐标式。

k=3/8+theta3/32、ell=1/8-theta3/32满足k+ell=1/2。A对两组取(k,ell)，B取(ell,k)。初始工作a包含theta1/32，b包含-theta1/32；初始raw本身不含这个改动。正文没有把两者混同。

p00=p11=1/8+t/4，p10=p01=3/8-t/4。由t_A=1/4+a/2+theta2/32得到r_A=3/16+a/8+theta2/128；B同理由b得到r_B。每个bit边际是r+s=1/2，相关结构由r控制。该化简只用于公式；完整564历史节点和814合法动作仍要由图保留，数值相等不导致历史合并。

## 2. 最后 B 行的净输入和方差

B后的质量是
-1+[(1-ell)a+(1-k)b]/2+(ell/2)eta+(k/2)xi。
进入B风险行还要扣该atom的Stop P与结束P(1+eta*xi)，而B开始P尚在风险外。因此
C_B=-1+[(1-ell)a+(1-k)b]/2-2P，
u=ell/2，v=k/2，U=u+v=1/4，
w=C_B+u*eta+v*xi-P*eta*xi。
这里费用位置与原完整契约一致，未把随机结束费用挪到外侧。

独立展开d=u*eta+v*xi-P*eta*xi：
E d=U/2-Pr；
E d²=(u²+v²)/2+r(2uv-2PU+P²)。
相减时常数项为(u-v)²/4，r的一次系数从-2PU加回UP后为2uv-PU+P²，二次项为-P²r²。这正是正文式(1)。既没有漏掉随机费用与两个bit的协方差，也没有把不同相关law误当独立bit。

C_B是共同平移，方差不含它。W_B作为精确方差非负；有向实现若用展开式得到区间下端负数，应按其严格外包含义处理，不能通过未经证明的数值截零宣称恒等式。求平方根仍应保存原净输入或同等方差恒等关系与端点平方见证。

S_B=sqrt(1+W_B/h)，F_B=-P+gamma[m_B-beta*h*(S_B-1)]，正确计入一次B开始、结束和最后Stop，而不重复任何以前费用。

## 3. 根四 continuation 的独立账核

- e0：A后工作(a0,b0)=((1-k)a,(1-ell)b)。下一动作B的完整值已经含其自身全部费用，根只再扣A/e0结束P，故w0=F_B(a0,b0)-P。
- e1：立即Stop。质量加k/2；根结束P与Stop P合2P，故w1=C_A+k/2。
- e2：同理w2=C_A+ell/2。
- e3：根结束2P；Reset另付P，把工作状态回同theta origin；随后B完整值为F_B(a,b)。所以w3=F_B(a,b)-3P。

Reset本身没有新增discount。它位于根A的continuation内，当然仍受到该已发生Flow外层gamma的时间折扣；正文式(3)-(4)准确保留这一嵌套层级，不是把整条路径的Reset费用完全移到根gamma外。

最坏选中路径A/e3→Reset→B/e3→Stop的资源为3+1+3+1=8，原动作均合法。n只因两次Flow下降，Reset不恢复n；raw在Reset时carry，然后被实际B更新覆盖。两B输入的不同来源在(3)中正确区分。

根按(r,s,s,r)求m_A、M_A、W_A，外扣开始P并乘gamma；外部两请求再固定平均。没有把两个请求做pooled risk，也没有把mu当可训练概率。式(4)每请求三个风险行，共六个，恰对应Q4 own可达路径；它不等于完整图的全部optimal backups。

## 4. B 行微分逐项核验

任意方向下da=dtheta1/32、db=-dtheta1/32、dk=dtheta3/32、dell=-dtheta3/32，故du=dell/2、dv=dk/2且dU=0。

dr_B=db/8+dtheta2/128是law的状态间接项与theta2直接项之和。dC_B分别含当前a/b方向和alpha的负乘积项；因此dm_B=dC_B-P dr_B。一般独立u/v控制本应还有dU/2，但本注册族dU=0，正文已准确限定。

对(1)微分：
首项为(u-v)(du-dv)/2；
dr系数为2uv-PU+P²-2P²r；
u/v项为2r(v du+u dv)，另一个-P*r*dU恰因dU=0消失。
这与式(5)逐项相同，不是遗漏了该项。

风险外层beta*h与dS=dW/(2hS)中的h抵消，故式(6)是gamma[dm-beta*dW/(2S)]；没有额外乘h或1/h。所有S≥1，主盒内没有根分母奇点。

## 5. 两 B 调用与根微分

w0的实际状态方向必须为
da0=(1-k)da-a dk，
db0=(1-ell)db-b dell。
它包含A第一次真实物理更新造成的theta3路径。w3使用原origin方向da,db，而不是A/e3后的方向，更不是常数detach。两处B同时共享theta2/theta3的直接影响，不能把“同一函数”误当只消费一份参数梯度。

根的dC_A、dw1/dw2包含相应k/ell的直接atom贡献；dw0/dw3分别来自上述两个完整B微分。dr_A=da/8+dtheta2/128，ds=-dr_A。根均值微分因此分成：
r*(dw0+dw3)+s*(dw1+dw2)，及dr*(w0+w3-w1-w2)。
第二矩同理有2p*w*dw和dp*w²两部分；dW=dM-2m*dm。式(7)的各项和外部1/2种子都正确。

这是一条对闭式moment表达式直接求导的路线，不使用图反向的q或psi。同一目标的图反向应含其自身omega、gamma以及law项；primitive提供的总theta JVP不能再次沿物理链重复加总。比较两个实现时，闭式公式仍共享原输入和模型定义；它不是独立数据来源。

## 6. 支持与可微性的前提

最终115b已经证明主theta盒全部完整动作、各固定策略与最优表的净risk输入满足统一正支持间隙；因此这里使用signed表达式等于原概率约束G+，而非未经检查换算子。该条件不自动适用于父合同另列的beta2截断输入、零名义概率或真实模型。

Q4的动作按历史预定，不含argmax；所有条件状态和law是theta光滑函数，正支持与S≥1给整个盒的普通方向微分。两参数曝光受k+ell=1/2约束；不得把本dU=0导数当一般四份额控制微分。beta、h、gamma、费用、mu在本公式中固定；若未来训练这些量，需加自己的导数项，不能沿用本式冒认完整梯度。

beta=0对照可以另作符号退化，但本文当前固定beta=1/2，未执行beta0数值资格。即使主图每个风险行光滑，完整Bellman max仍可并列，本oracle不能给任意argmax普通导数。

## 7. 验收覆盖与明确不能检测的变异

最终文案正确收窄了两类过宽主张：
1. 本策略Reset后立即B，且B覆盖raw；Reset错误改raw可能在随后的输出中被覆盖，仅凭(4)无法判别。
2. n或budget非法退款若没有改变Q4的动作、费用或最终生成，(4)也可能不变。

因此这两类应由完整图的资源/clock/raw/origin身份逐步核，不可用闭式值相等代替。类似地，任意有限点对照都可能出现特殊取消；正文列出的六类错误是该不同代数结构能帮助定位的依赖，不是未经证明“任意单点必拒全部实现错误”的普遍定理。

不同相关law、随机post fee、Reset同theta origin、两次B共享参数、真实law导数、固定mu等关键路径在式子中都显式存在。实现验收必须保存theta、两origin、k/ell、各r、四w、所有根区间与方向，不只报一个最终浮点J或grad。

## 8. 最小后续实现与结论

可以把(1)-(7)实现为独立小oracle：只消费同一theta和固定常量，使用与图reverse不同的闭式moment微分；所有根及除法用严格有向区间和平方见证。图/梯度actual与该oracle actual分别保存，比较同一mu、同一Q4 own目标；如区间不分离或过宽，保留unknown/HOLD，不宣称近似相等就是实数恒等式。

本审阅不要求新增无关实验，也没有实现或运行该oracle。当前最终math must_fix=[]，条件为原模型、固定策略、正确费用/clock和全盒支持。实际训练改进仍需自己的候选lower严格高于当前own upper；全图最优、共享actor可实现性及自然媒体资格另立，不由本证明推出。
