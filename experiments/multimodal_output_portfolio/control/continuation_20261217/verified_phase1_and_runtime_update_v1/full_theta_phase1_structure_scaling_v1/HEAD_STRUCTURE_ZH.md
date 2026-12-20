# 固定 text 与有限 head 的结构条件

本附录只作静态推导，不改变已冻结Phase I，不执行模型、数值rank、solver或新候选。原三law、32κ/每law、Q0不回退及全部profile保持。依据为已全文读取的model Git 281650ab9c84f747bf87d44b771c5837e12ae51b、tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f、codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97。

## 1. text精确保留

在相同embedding、mask及已准入的确定执行语义下，参数分adapter A、text head T、其余R。实际tree保存c=initial_A(E,M)。text私有输入只有c或tanh(c±δ)，后接W_T、b_T及原UTF-8 selector/codec，不读取当前flow state、policy、其他heads或target。

若A、T、输入和对应算子保持相同字节，且c不被修改，则任意R变化保留同一innovation下的text字节。证明直接按函数依赖：initial不含R，私有输入只含c和固定δ，text仿射及selector也不含R；沿调用序列逐项相同。

完整tree的19次text调用/每context、73叶text内容均保持。训练baseline字节已全部等target，故每叶质量1，任意归一合法law的期望也为1。这不证明其他模态、完整性、payoff域或其余κ；对eval只可说保留自身baseline输出，未读取其值。

这是指定执行语义下的条件命题，不是任意Torch后端全域证明；实际新端点仍逐字核19份payload。实现应直接跳过冻结block写回并比较checkpoint片段，不能用名义零direction代替字节保留。

adapter 12304词、text head 16448×17=279616词，共291920；其余535203词含flow、policy和三个nontext heads。该子空间只限制一次提案，其失败不证明原827123参数类不可行。

## 2. 17列head矩阵

给定固定private feature v_i，写X_i=(v_i,1)，X有17列；单输出的实数仿射值为Xw，w∈[-4,4]^17。无box时Xw=r可解当且仅当r∈col(X)，等价于每个z∈ker(Xᵀ)满足zᵀr=0。有box还需同一解落入[-4,4]^17。最小范数解不自动满足box、F32、codec或三law。

text一般为8context×3views共24行。tanh(c±δ)不能视为可线性消掉的一条共用创新方向；未计算实际rank/残差/box，不能假定任意24个目标可独立拟合。

若强制每context三种raw输出一样，则非bias系数须正交于16个差向量v_c,±−v_c,0；如果该16×16差矩阵满秩，只能留下共用bias。本附录没有声称实际矩阵满秩。

κ=1并不要求raw logits相等。text只需目标token严格胜过索引较小的允许token、弱胜过索引较大者，EOS-only位置按原规则。不同logits可以输出同一bytes。所以插值rank障碍不能当作text门不可行证书。nontext落入目标整数codec单元是充分条件，真实门则是law下平均平方误差；将单元再缩成中心插值同样新增限制。

## 3. 固定feature条件

冻结adapter/flow仍不自动固定nontext后继feature：
h1=flow(h0,a,feedback(codec(head(h0,a,σ))))。
head改变可经actual feedback改变h1；须另证明反馈或flow输出保持，才可用同一X作候选保证。冻结baseline feedback的X只能作提案代理。

原baseline每context有7个public child类，nontext每head的不同private feature至多1+2+2×7=17个，八context至多136行。这仍不是逐行独立参数，也不能在候选重分组后沿用旧数值。

TREE所存head argument在创新之前，±分支还经历tanh。不能把这些argument直接当成实际private X，或用实数代数冒充F32词。未来rank/拟合需另冻结真实feature采集及预算，本附录未执行。

## 4. 复用质量梯度的受限方向

若完整48条原生VJP已正常收到，可在后继考虑固定参数坐标mask D：adapter与text head置0，其余置1。同一baseline梯度定义B*_k=D B_k。原σ不变也保留|B*|≤headroom及2^-13；同一||c||1≤1保持原名义box/L2界，实际F32编辑门仍逐词核验。

这不需新的VJP，但必须重新形成A*_jk=g_jᵀD B_k；不能在旧48×48矩阵简单删行/列，因为D作用于827123参数坐标。真实更新需直接保留冻结block字节；原96质量和三law/profile全部照常验收。

它是更小的提案族，不保证其余κ改善；与另一文的t尺度换元、basis扩展应分别标记。若同时改多项，不能将实测改善只归因于一项。当前原运行不能因本附录被重写；这里没有新执行合同或成功候选。
