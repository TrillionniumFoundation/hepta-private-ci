# 实际共享参数 joint bundle：固定 partial 点功能合同 v1

## 1. 结论与边界

本包补的是实际 NeuralMedia 的 joint bundle、质量前向捕获、公开别名共同切向量和两个输出通道的共享参数回传。它不是训练臂，不生成新 θ，不求 LP，也不把恢复 H/S 当成 NDU。

固定输入是已正常独立接收的半步 checkpoint d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。ROOT 接收42e44bf0795ce7676421c8d5e733faa2bffb031a明确：79/96 原质量门通过，thetaF=null。PARAMETERS d1a66f5eaaf2d6b4774db9638099d5e0064dff82 的 endpoints[1] 给出了相对原677d θ0的精确范数。所有代码都保持该 checkpoint 逐字不变；旧未知 round2 和新未知 Colab 数据DAG任务都不是本功能菜单的重放对象。

原模型281650ab9c84f747bf87d44b771c5837e12ae51b保持原字：十六块827123 F32词，四保护块 adapter_w、adapter_b、head0_w、head0_b 仍与原 θ0逐字相同，包括负零。完整十六块均接入autograd；功能输出记录未投影原生梯度的全部块身份，未来训练方向才按合同投影保护块。本包三个方向探针都在自由块中，不声明已独立证明827123维整个Jacobian。

接口v2 69391f956c6592d944d7b23086e32caa21639ea0和其勘误ec67ad66e5afd52ffe04877b48cc2869df392670是本实现依据；它们没有被改写为已完成的训练成果。

## 2. 原实际路径与两阶段构造

每个context仍调用原model.initial一次、model.head 76次（每个模态19次）、model.advance 8次、model.policy 9次。payload下标保持实际TREE的0…75；leaf仍0…72，每叶完整含四输出。文字head始终以初始c=h0为输入；其他head使用对应h。initial内有四次TF.linear，另外model.linear可观察到101次：76 head、16 flow、9 policy；这两项计数分开。

为了在任何后继被使用前构造完整公开类反馈，前向先调用4个初始head，再调用8个第一阶段head，最后构造全部后继head。这只改变无状态调用的日程，不增加或删除head。原NeuralMedia的这几种调用无随机采样、无状态更新；功能准入仍逐个核全部76个实际F32 head的既存SHA，并保存每次真实返回的完整原字。不能仅凭“纯函数”口头保证机器结果相同。

本固定合同要求八个literal root不同；独立STRUCTURE 16de0db489b91501bc90c01703c38a9b660d1355中的整个cohort root类、56 child成员类、无跨root child alias必须逐项对齐。当前每context的七child类是text两分支合并及六个非text单分支。这个准入故意只覆盖固定d082点，不是任意未来thetaF的通用合并器。

## 3. 质量捕获和共享公开切向量

archive准入仅读取已存在的78成员ZIP（TREE、CALLS、76媒体原字），绑定独立重解码的每叶质量和三律来源。这里零模型forward、零媒体decode。训练bank另按旧helper调用64次input/target decode；没有新模型输出codec调用。

质量前向在已计费的76个head输出上同时计算codec尺度一致的软量：
- image/video: z_soft=127.5(raw+1)，质量span=255；
- audio: z_soft=32767raw，质量span=65535；
- feedback用15个分箱均值及有效标志；audio为(32767/32768)raw，其他非text为raw。

这些参考只做detach、完整字节序列化和内容hash，不重新调用head。quality graph建立后，objective graph以同一θ和这些已固定参考再做一次已计费前向。objective不能重新捕获参考来伪装固定函数的导数。

设G为anchor公开child类，rho_n为固定anchor条件prefix概率，和为1。共同反馈代理是

o_G(theta)=o_G^hard + Σ[n∈G] rho_n (s_n(theta)−s_n(theta_bar))。

数学层使用同一共同o_G以及同一c、action、mask，因而共同state和policy是同一函数。本实现更强地让同类后继真正复用同一state tensor和actor tensor。重复的原advance/policy调用保留为9/8日程内的forward审计，不能产生第二个独立决策tensor。合并依据是literal public bytes，不是状态接近、偶然权重相等或latent标签。

当前唯一多成员类是text，反馈切向量为零。这里的“零”只指固定text feedback；text动作后的flow、policy和随后非text head仍有梯度。非text多成员类的普遍推广还须独立冻结实际分组和完整观察语义，不能由本固定七类测试自动宣称完成。

## 4. 同图的质量、Q32终值与概率代理

对每个payload的质量，固定实值公式为

q_tilde(theta)=q_hard(theta_bar)+q_soft(theta)−q_soft(theta_bar)。

非dyadic硬质量在Torch中是明确的F64表示；它不替代原有理门。文字质量固定为已验证的1。每叶联合质量

g(q)=Σ_m q_m/8 + min_m(q_m)/2。

min在相等的“表示F64”最小值上取均匀超梯度；唯一最小值时是普通导数。该固定超梯度不是所有方向的真正方向导数；本包不做改变参数后的普通FD，也不把tie探针当全光滑证明。

实际净收益φ_Q32由原叶质量、一次fee及原ties-even Q32核对。fee(depth)分别为10/64、15/64、19/64。终值代理为

φ_tilde(theta)=φ_Q32(theta_bar)+g(q_tilde(theta))−g(q_tilde(theta_bar))。

差项不再扣费。资源控制只用19/64−fee作为常数终值。所有输入仍必须处于原[0,1]域；不clip、不平移隐藏failure=-1。本固定点的正域已在独立接收中验证，本包仍逐项检查。

连续actor由实际F32 softmax返回p_f32转F64后按其实际总和归一：
q_C=(1+11 p_f32/sum(p_f32))/16。
主目标legacy的局部代理为q_H(theta_bar)+q_C(theta)−q_C(theta_bar)，并非Hamilton导数。anchor值恰为原1+11剩余配额law。质量六输出统一改为m=1,2,3分别使用连续质量和这个legacy值锚定的连续概率代理；不是旧legacy-cell固定概率的六行照搬。fine没有被冒称可微，它仍须在未来实际候选上独立验收。

每个graph将90个actor值、146个叶概率、80个raw edge值与独立有理原件对账：legacy全部要求精确相等，continuous要求误差≤2^-48。16个graph共5056次这类点值检查。该阈值是固定功能一致性门，不是完整超越函数或GPU误差证明。

## 5. public DAG两个质量通道

给每个public组G一组conditional leaf raw weights μ_l，根的raw weights是STOP μ_0和组总质量W_G=Σ_G μ_l。原GraphSpec有73叶、7内节点和根，raw edge总数80。使用原bridge9ec11c…和core12d44f…，固定NDU profile为alpha=1/4、F(u)=9u/8+u³/64；mean/resource profile为F=id、alpha=0。

对某leaf质量φ和概率质量μ，固定GraphSpec反向有两条概率路径：
- 内conditional raw weight的cotangent；
- 根的W_G的cotangent。

因此dJ/dμ_l = B_inner,l + B_root,G（已包含各自上游node adjoint）；STOP只有根STOP项。遗漏第二项会丢掉组质量变化。随后按物理μ=q_root*q_child/2或/4的乘积法则传播，并把同一公开actor的全部物理使用先相加。最后才走floor-mixture原p导数

dJ/dp_k = 11/(16R) [s_k−Σ_j(p_j/R)s_j]，R=Σp。

本包用另一段标量代码从已保存的80个cotangent逆推全40个canonical raw-policy坐标，再与Torch停在八个raw policy tensors上的VJP比较。每context三个目标，共960坐标。它不重复NDU inverse，不在每个alias独立优化，也不把q的logit当成p的logit。

完整共享参数VJP是
grad_theta J = J_phi(theta)^T c_phi + J_w(theta)^T c_w。
两个Jacobian来自同一次shared theta graph；encoder初值、flow、head、policy、feedback的出现都按同一参数顺序累加。每context根未平均。当前功能检查不额外除8；将来24 objective梯度按arm固定F64累加之后只除8一次。若改用全cohort虚拟平均根，则必须换合同，不能再次/8。

## 6. 独立性分层与固定探针

verify_joint_functional每context:
1. quality forward/capture一次；六个原生F32质量VJP。
2. objective forward一次，固定refs；三目标各一次输出伴随、raw-actor VJP和完整parameter VJP。
3. NDU terminal-only和raw-weight-only各一次完整parameter VJP，对全部827123词检查和全VJP的数值线性一致性。
4. 两个同public text分支的同一tensor相减，另一次VJP检查全827123词为数值零（含可能的±0）。
5. 两种graph各对三个固定自由块方向做保存值F64切向量：flow1_b第0坐标，policy_b的e0−e1，head2_b全1。它们不是训练步长，不写入参数，也不声称满足用于候选的radius约束。

保存值参考独立展开线性层、tanh、softmax、F64归一化、15-bin反馈、质量MSE、联合min、概率乘积和DAG两cotangent收缩，不调用autograd、不重跑model/head/codec。三个方向总共216 scalar comparisons；另外24次actor-only VJP产生960完整actor comparisons。F64参考只测试三个方向，不是全Jacobian穷举。

policy中间F32 tanh返回没有被原model公开。参考明确使用math.tanh(保存的F32 preactivation)，每graph八actor×5=40次，16graph共640次。它与Torch保存F32 tanh的backward不同；flow用保存的flow2输入、state，head用保存的raw/private。所有数值一致性门预设为2^-32+2^-10 max(|a|,|b|)，逐项保留误差，不称严格舍入上界或逐字机器Jacobian等价。非finite直接失败，绝不靠扩大容差补成功。

原mean/NDU值与既有HALF_ASSESSMENT中同context、同legacy law的Q80区间两端核到2^-40(1+maxabs)；resource与同原law的精确期望费对账。24值检查没有新的exact Q80 inverse搜索。输出伴随仍由原binary64 core计算24次图、192次local（64次implicit，各最多96步），并非零数学计算。

## 7. 原字输出与资源

每graph完整保存真实head、initial/state/policy、捕获linear输入和policy pre-tanh、叶quality/terminal/rawweights/masses。每graph212段共3,647,856 B，按顺序写到一个FORWARD.bin，附每段offset/长度/dtype/shape/SHA。16个图58,365,696 B；不根据值相同去掉已声明forward。图的重复原字可以验证相同，但没有用dedup降低原预算。

每context还保存固定refs、三组完整terminal/raw-weight cotangent F64字、原生各块梯度SHA和三方向投影、全部比较及forward索引。完整827123词梯度参与finite/两个通道/alias检查，但本功能包不保存全部96梯度文件，因此这些hash不能被后继训练当作可重建的方向库。

八个原ZIP已达8,829,309 B，本新合同全部102件输入/源共约19.45MB，另有INPUT和固定解释器。它不适配当前Colab私有8MiB总输入、45CPU/60wall合同。ROOT决定实际合法载体；本包不绕过profile，CPU具体亲和仍须由ROOT在唯一具体INPUT中冻结。

提议工作上限180CPU/240wall，含cold import；总发布188CPU/250wall；RLIMIT_CPU189/190，真实cgroup1GiB/swap0/100%CPU、单core、nice15。零child/网络/solver/优化器。wrapper将原始cgroup累计CPU和自身CPU较大者全额计费。地址空间沿原Torch环境无限，由真实cgroup限制物理内存。数据与源码完整读取不超过64MiB；全部产物72MiB、单文件4MiB，失败publication保留512KiB余量。容量上限不是耗时保证，超预算只保存实际前缀。

## 8. 后续仍缺什么

完整功能正常只关闭这个固定点的接口菜单，不关闭17个κ，不产生thetaF，不证明硬codec、Hamilton、Q32、public partition变化的导数或全局收敛。不能从相同forward head或此次数值VJP对账推出任意未来checkpoint的部署互操作。

真正三臂训练仍需新的正常共同thetaF，重新捕获该θF上的refs、48质量和24目标原生梯度、同预算LP、九实际F32候选及全九cold验收；所有96原κ、原θ0总半径、四保护块和完整三law菜单保持。当前恢复H/S排序与NDU优化之间的目标区别没有被本功能检查消除。

## 9. 最终有限载体补充

run_joint_functional.py 在解释器读取前核常规文件和16MiB特殊上限，INPUT原字计入64MiB显式读取预算。出版阶段只读取实际报告目录，逐件封存已存在原字（最多64件、总72MiB），因此被中断写入的真实prefix不会被补成科学结果。此publication读取与正常Python import读取分别注明范围，没有加入新forward或VJP。当前102固定件精确19,450,928 B，模板下完整显式读取上界47,874,632 B；ROOT绑定唯一CPU后具体INPUT长度可能仅作相应metadata差分，64MiB门不变。
