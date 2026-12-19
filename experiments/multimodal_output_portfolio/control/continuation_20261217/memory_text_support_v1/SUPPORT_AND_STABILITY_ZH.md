# 持久初态文本：有限支持约化与保持输出的参数域

绑定模型fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c、实际memory tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f及codec1e6ede5207f0a41ab642e5d551460e025e1b5f97。本推导不改已冻结14块单步训练或32底线，没有执行新候选。

## 三个文本值覆盖固定路由树

固定情境i，编码e_i、输入mask m_i，c_i=initial_theta(e_i,m_i)。当前四模态在场且都请求输出。令

$$
v_{i,0}=c_i,\quad v_{i,\sigma}=\tanh(c_i+\sigma\delta),\quad
D_\theta(i,\sigma)=\operatorname{Decode}(W_0v_{i,\sigma}+b_0),
\qquad \sigma\in\{-1,+1\},
$$

其中delta_j=(2j-15)/240，j=0,...,15。根采用sigma=0；文本动作采用正负创新；单次生成内权重和c_i固定。

**命题1。** 对任意有限深度的这种memory路由，任一终端文字属于{D(i,0),D(i,-1),D(i,+1)}。若三者均结构有效且等于固定目标文字，则每叶文字质量为1，任何合法完整law的条件文字均值也为1。

证明：根在集合内，非文字动作保留文字，文字动作替换为集合中的另两项之一；归纳后STOP只是选择当前文字。正确字节经原codec取得质量1。完整law保留全部FAIL质量及概率；前提检查三种可达文本自身有效，不能删除失败叶。

当前H2每情境19次文本发生：根1、首步2、末层16。八情境152次发生由8×3=24个按情境与创新编号的探针覆盖，不同数值输入至多24个。因此，在上述固定路由和同一执行语义下，24个初态/创新探针足以覆盖文本发生。旧current-h末层依赖变化的h，不能继承这个约化；Q2固定152漂移特征的盒矛盾仍成立于其原域。

这是固定整段caption的结论。后继decoder若读取外部或跨生成的prefix、动态h、可变噪声、检索状态或在线更新的权重，必须重新定义状态和支持集合。

## 饱和底线

对完整有限law，p_l>=0、总和1，0<=q_l<=1，有

$$
\sum_l p_lq_l\ge1
\quad\Longleftrightarrow\quad
q_l=1\quad\text{for every }p_l>0.
$$

证明由非负项p_l(1-q_l)之和为零得到。零概率叶不在该结论内；若原count规则保证每个canonical叶正概率，才覆盖全部这些叶。

当前八条文本floor均精确为1。命题1给出可检查的充分条件。其余24个非文本条件均值和全局CE仍分别验收；文字不变不推出其它质量、联合质量、费用或CE改善。

## 精确算术下的显式稳定域

此节针对实数模型，实际F32须另核真实原字。令r_A为adapter权重/bias变化的联合Frobenius范数，r_T为text head权重/bias变化的联合范数。设

$$
E=\max_{i,m:\,m_{i,m}=1}\|e_{i,m}\|_2,\qquad d=16.
$$

typed adapter四个块分别作仿射、tanh及0/1 mask。逐块Cauchy--Schwarz和tanh的1-Lipschitz性给出

$$
\|c_i'-c_i\|_2\le\sqrt{1+E^2}\,r_A,\qquad
\|v_{i,\sigma}'-v_{i,\sigma}\|_2\le\sqrt{1+E^2}\,r_A.
$$

对每个目标前缀位置（含EOS），设正确类别a和竞争类别b的旧head行差均满足||w_a-w_b||_2<=M。把新旧logit差之差分解成旧行差乘(v'-v)，以及参数行差变化乘v'与bias变化。由于||v'||_2<=sqrt(d)，有

$$
|[(w_a'-w_b')^\top v'+b_a'-b_b']
 -[(w_a-w_b)^\top v+b_a-b_b]|
\le M\sqrt{1+E^2}\,r_A+\sqrt{2(d+1)}\,r_T.
$$

第二项系数来自两个互异类别参数的线性泛函范数sqrt(2(||v'||^2+1))。其界对所有前缀位置、竞争类别及三种创新同时适用。

若旧24个头的全部正确前缀/EOS最小严格margin为mu>0，且

$$
M\sqrt{1+E^2}\,r_A+\sqrt{34}\,r_T<\mu,
$$

则目标token仍为唯一argmax，三个完整文字保持正确。以r=sqrt(r_A^2+r_T^2)统一表示时，充分条件为

$$
r\sqrt{M^2(1+E^2)+34}<\mu.
$$

参数盒|W|<=4给M<=8sqrt(16)=32。仅另有精确E<=1时，系数才可用sqrt(2082)上界。实际单位向量的浮点容差不自动证明精确E<=1；可从冻结F32编码的精确表示值另求E。此域可能保守，不保证域内存在strict CE收益，也未新增为当前训练半径门；post-soft repair的R8仍不是incumbent总半径。

## 可实现后继

冻结adapter_w、adapter_b、head0_w、head0_b使r_A=r_T=0；连同既有policy两块固定，剩flow四块和非文本head六块共535088词。未来独立版本可使用这个子空间，再核冻结参数原字、fresh c、所有文本head/raw对应相等，以及候选同一完整law的CE和32底线。当前propose明确要求14块可导，后继须显式增加active集合，不能偷偷换requires_grad后冒用旧接口。

后继文本缓存可绑定编码/mask、adapter/head权重、创新、codec及数值runtime身份，只计算三种纯函数结果，并如实计数实际调用。缓存必须另冻协议，不能把当前要求152次实际头的工作负载改成24次而宣称等量实验。

HIA可承担固定初态/版本所有权、预算和整数NDU更新；当前F32张量/反向传播/GPU能力须分别实现和验证。一次14块proposal继续按已审源执行。本节子空间、稳定域与缓存均没有新的实际收益或性能结果。

## 独审边界与字面修订

独审15414637a826a651dea67d12c35f101c1c7010ca覆盖原稿c694ac9e33736fe8f4976b6d6a427f955f36775c。本版仅改“至多24个不同数值输入”及“外部或跨生成prefix”两处措辞并附此说明，公式和本轮训练门不变。当前codec内部的确定性UTF8前缀处理仍属于D(i,σ)。任意有限深度命题是同一替换机制的数学扩展，实际树/费用接口仍H2。FAIL保留单项文字质量、只把整体reward设为−1；其它FAIL语义需另核。μ必须为exact-real logits的严格正margin，正确文字可由tie产生，不能单由正确文字或F32 margin取得这一假设。
