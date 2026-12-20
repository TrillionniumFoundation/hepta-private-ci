# 全72节点共享头：原115参数box4的准确90系数表示

状态：原源码静态核对与纯推导。未计算矩阵rank、未训练、未运行forward/solver/模型/AST/import。已有1920、dual transport、root variance冻结包均不改。

## 1. 剩余gap不能预先归因

当前已证lower来自两个stage各一个固定q，共8个概率自由度，是原共享头类的候选子类。upper来自保留alias、feature alias、root Lipschitz等必要条件的occupancy外松弛。因此gap同时包含：lower候选类可能过窄，以及upper可能还未表达共享参数的全部共同实现性。没有证据把全部gap仅归因于某一项。

inner解析扣减约1.17e-5、zero-LP相对再改善约5.90e-7；ROOT根floor实际扣减约0.00045922，当前upper约0.6437827347、lower约0.6269311478、gap上限约0.0168515869。这支持将主工作转向全72节点共同共享头，不证明哪种方向必有多大收益。

## 2. 原始代码与当前catalogue前提

原ZIP neural_media_model.original.py 的SHAPES明确 policy_w=(5,22)、policy_b=(5,)，共115参数；checkpoint逐项要求绝对值<=4。policy实际是

p(h,r,m)=softmax(1.5*tanh(W[h,r/2,(2-r)/2,m]+bias))，
q=(1+11p)/16。

原catalogue有8contexts、每context9个decision nodes。所有节点的四个completed masks均为1；root budget=(1,0)，八个child budget=(1/2,1/2)。此前catalogue核验已逐节点确认这些事实。

下面只是该固定catalogue的exact-real等价表示。它不是整个模型在所有missing-modality masks上的压缩，也不保证F32运算顺序/字节等价。Hamilton16及部署门仍独立。

## 3. 每动作23个原参数准确投影为18个有效系数

对一个动作，记16个state权重为w，两个budget权重为u,v，四个mask权重及bias之和为S。原box4给

w_k∈[-4,4]，u,v∈[-4,4]，S∈[-20,20]。

定义root offset a=S+u，child offset b=S+(u+v)/2。则全部72节点的preactivation恰为

t_n=w^T h_n+a，n为root；
t_n=w^T h_n+b，n为child。

每动作16+2=18，五动作共90个有效系数。这是“至多90个系数”的准确参数化；本件未算feature rank，不能声称intrinsic dimension已确认为90。

### 命题：原box4的stage投影恰为六边形

可实现的(a,b)恰满足

|a|<=24，|2b-a|<=24，|a-b|<=4。

必要性来自a=S+u、2b-a=S+v、a-b=(u-v)/2。

充分性：S须同时落入[-20,20]、[a-4,a+4]、[2b-a-4,2b-a+4]。三条不等式分别保证三个区间两两相交；一维区间两两相交蕴含公共交点。可取最大下端点与最小上端点的中点为确定性S。令u=a-S、v=2b-a-S，二者均在[-4,4]；把bias及四个mask权重各设S/5，五者也均在[-4,4]且和为S。state权重不动。因此可以准确lift回115个原参数，在全部72节点保留每一个preactivation、p、q、quality与NDU。

六个(a,b)顶点：
(-24,-24)、(-16,-20)、(24,20)、(24,24)、(16,20)、(-24,-20)。

不能把a,b各自限于[-4,4]：这会丢失合法原策略。也不能只用|a|、|b|<=24而丢掉stage差的耦合。六边形三对线性约束须完整保留。

## 4. 全72节点必须一次共用同一组90系数

五动作各有16个state权重、两个stage offsets。root和child共用同一组80个state权重。每个节点同时应用原1.5*tanh、softmax和(1+11p)/16。

不能独立给64个physical child各训练一套q，也不能拼接不同context最优。这种参数化自动保持同feature节点相同q，非alias节点也由共同w耦合。只满足成对Lipschitz并不自动满足joint preactivation表示。

这一步准确覆盖原115 box4在当前catalogue上的策略类，包含当前state权重全0的8DOF候选，并解除其节点间统一q的额外限制。是否在32κ可行集内带来严格更高值，需要实际候选及证书决定。

## 5. 全72节点的解析梯度

固定一个context的73个叶质量、收益与物理path。令μ_i为叶mass，public group总mass W_G、条件均值m_G、variance V_G、NDU y_G=g(m_G−αV_G)，g=h^{-1}。全局目标仍是原8context平均，不平均三个profile。

对group内叶i，令
B_i=φ_i−m_G−α((φ_i−m_G)^2−V_G)，
d_G=1/(a_h+3b_h y_G²)。
则 ∂y_G/∂μ_i=d_G B_i/W_G。

根均值m_0=w_0φ_STOP+sum_G W_G y_G，根值y_0，d_0=1/(a_h+3b_h y_0²)。在sum μ=1的切空间，一个可用leaf sensitivity为

s_i=d_0[(1+2αm_0)y_G−αy_G²+
        (1−2α(y_G−m_0))d_G B_i]，i∈G；
s_STOP=d_0[(1+2αm_0)φ_STOP−αφ_STOP²]。

这里第一项是root weight变化，第二项是inner conditional value变化；两者不能漏掉其一。root权重按未归一表达求导，任何共同常数差在后续softmax的零和切方向抵消。mean profile取α=0、a_h=1、b_h=0，此式准确退化为s_i=φ_i，可作代数对照。MV取α=1/4、a_h=1、b_h=0；implicit取原α=1/4、a_h=9/8、b_h=1/64。

每个physical child n的reach为q_root,parent/2，其叶mass为reach ×q_n,action×chance。对同一q_root动作的所有physical branches求和；对q_n动作只对其STOP或两refine叶求和。乘原context权重1/8后得到每个node的G_n=∂J/∂q_n。

令t_n为五个preactivation，p_n=softmax(1.5tanh t_n)。则

v_n=(33/32) sech²(t_n) ⊙p_n⊙(G_n−〈p_n,G_n〉1)。

这是∂J/∂t_n。共享梯度为
∂J/∂w_{a,k}=sum_{all72 n}v_{n,a}h_{n,k}，
∂J/∂a_a=sum_{root n}v_{n,a}，
∂J/∂b_a=sum_{child n}v_{n,a}。

quality梯度用原各叶quality替换leaf sensitivity，仍保留全部branch和root-child product。将quality−κ中心化只利用概率和为1，不改变κ。

## 6. 优先实做：两次公平全90系数训练，再独立认证

下一有限训练菜单应从同一个已证index3策略构造state权重全0的stage seed，同时分别训练原implicit主目标与mean强基线。二者均使用全90系数、同原quality/guard、同SLSQP maxiter80、ftol1e-12和同一共享总25CPU/40wall预算；不能给主目标额外restart或给mean较弱结构。三个profile都对每个最终候选分别评价，mean若更强必须保留。

polytope用80个[-4,4] state bounds及每动作六边形六行精确线性约束。不能沿用旧8logit参数的±log15 bounds去限制90系数，也不必再以P15人工缩小完整共享头类：原头结构本身给latent p比值<exp3<21。

启动阶段可以只输出数值proposal和全部72节点law，绝不把SLSQP success作为新增lower。后继必须以准确lift后的115原参数或等价90系数验证全32κ及原δ/γ guard，再用包含tanh/exp误差的有理包围证明原三profile NDU；binary64 score只作搜索，不作证书。旧v3已证lower继续保留。

必须区分两个门：
1. 新最终policy的严格可行性/NDU lower；
2. 从旧policy到新policy的整个更新路径是否可行。

旧q线段的quality是二次多项式，但90参数线段经过tanh/softmax后不是二次式。不能把旧quadratic ray checker直接套上；也不能在每节点混合两个q后声称混合仍由同一个原共享头实现。完整parameter线段虽留在凸hexagon/box里，quality仍须另作可靠interval或导数区间检查。若只证明endpoint，必须明确整个更新路径尚未被证明，不能声称该门闭合。

此处“全参数训练”仍是固定generator/catalogue下的115 policy参数类，未训练其余827008 generator参数，也未解决未见输入/缺失模态泛化。

## 7. 可以并行诊断upper，但不代替提高lower

同stage的两个节点n,m共享同一w，故
||t_n−t_m||∞<=4||h_n−h_m||1。
单个q分量对t的L∞ Lipschitz常数<=33/64（softmax行梯度L1<=1/2、外系数11/16、tanh系数3/2）。所以

|q_n,a−q_m,a|<= (33/16)||h_n−h_m||1。

这对所有原box4共享头有效。两个同一root动作的child siblings有相同reach r=u_parent/2，因此直接得到线性occupancy必要行

|u_n,a−u_m,a| <= (33/32)||h_n−h_m||1 u_parent。

固定8contexts×4sibling pairs×5actions×2directions，共320行。它们表达同一共享头在child states上的部分约束；可强化原upper并保持32κ，但仍不足以取代全72节点共同preactivation表示。原alias siblings也照列，某些行可能由alias已蕴含，不能预报新行一定缩多少gap。

任意两个不同reach的child则出现u_n r_m−u_m r_n等bilinear项，不能把同reach线性式直接照搬。更完整的upper可引入共同90系数与非线性graph外包围，需独立冻结成本；最坏branch维数仍高，不能把局部SLSQP或有限branch宣布global optimum。

## 8. 本件关闭与未关闭的事项

已给原115 box4到90系数的双向精确映射、保留全72共同耦合的梯度、同预算mean对照要求，以及320条必要child耦合行的纯推导。未执行任何新science。

尚需实际完成：两个全90训练proposal、可信tanh/exp及NDU认证、原quality/guard的严格验收、如有更新路径要求则其全段证明；然后才判断8DOF下界是否是主要瓶颈。仍不预报所有blocker已闭合，不宣布全局最优。
