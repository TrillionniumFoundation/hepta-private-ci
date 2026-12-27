# 最终文本答案给参数场什么边界：自回归定义与条件证明

日期：2026-12-19。本文仅定义研究对象并给出条件证明；没有模型、模拟或远端执行，也没有修改既有冻结实验。本节接续 [一般参数场局部逆问题](FBSDE_INVERSE_BOUNDARY_ZH.md)。

## 1. 先固定“同一个答案”的含义

固定 tokenizer、完整聊天模板、prompt token 序列 x、有限词表 \(\mathcal V\)、停止规则和最大新token数。给定目标token序列
\[
y=(y_1,\dots,y_T),\qquad y_T={\rm EOS},\quad
y_t\ne{\rm EOS}\ (t<T),\quad {\rm max\_new\_tokens}\ge T.
\]
以下定理使用确定模型打分、纯自回归、唯一EOS停止且不另启用提前stop-string的协议，无额外工具或隐藏步骤。多EOS系统需指定停止集合并禁止目标中提前出现其成员；其他截断、stop-string和渲染也须另行纳入定义。

定义第t步的 teacher prefix 为 \(s_t=x\mathbin{\|}y_{<t}\)，模型全词表有限logits为 \(\ell_\theta(v;s_t)\)。teacher prefix是一个输入条件，不是已经证明模型会自行生成的历史。

只给可见文本s时，通常应先定义所有满足渲染和终止规则的token轨迹集合 \(\mathcal Y(s)\)。观测约束是这些轨迹事件的并集；不能把未经确认的一个tokenization当成唯一观测。若要求语义正确，还需另外定义可接受答案集合或验证器。以下定理针对明确固定的y。

## 2. 确定 greedy 的逐前缀全词表边界

规定decoder每步取logits最大者，并固定tie-breaking函数 \(\tau_{\rm tie}\)。定义全部竞争margin：
\[
h_{t,v}(\theta)=\ell_\theta(y_t;s_t)-\ell_\theta(v;s_t),
\qquad t=1,\ldots,T,\ v\in\mathcal V\setminus\{y_t\}.
\]
**充分条件：**若某 \(\gamma>0\) 满足所有 \(h_{t,v}(\theta)\ge\gamma\)，则greedy从x生成完整y，并恰在第T步遇EOS停止。

证明用prefix归纳。第1步实际prefix就是 \(s_1=x\)，严格margin使 \(y_1\) 成为唯一最大者。若前t−1步已等于 \(y_{<t}\)，实际prefix就是 \(s_t\)，故第t步同样唯一选择 \(y_t\)。目标前T−1步无EOS，因而没有提前终止；第T步选择EOS并停止。最大长度条件排除了此前强制截断。证毕。

当 \(\gamma=0\) 时，仅有 \(h_{t,v}\ge0\) 不足够；还须在每步满足
\[
\tau_{\rm tie}\!\left(\operatorname{argmax}_{v\in\mathcal V}
\ell_\theta(v;s_t)\right)=y_t .
\]
对上述固定decoder，“所有非负margin加这些tie条件”是输出y的必要且充分条件，必要性也沿实际prefix逐步成立。预先指定的正gamma是更强的鲁棒条件，不是所有正确输出都必须满足该预设数值。

若logits在连续参数域内部对theta连续，而且某参数的整条路径严格获胜，则有限个margin的最小值为正。连续性给出一个参数邻域，其中所有margin仍为正，完整greedy答案保持不变。因此在这种连续域内，单条严格greedy答案对应整个开放邻域，不能局部唯一确定参数；此邻域论证不直接断言离散F32参数网格内一定含另一点。

## 3. 有限margin与概率1的区别

作为logit向量的代数条件，令目标logit为gamma、其余为0，即可用有限值满足margin gamma。这没有证明某个给定网络能同时实现所有目标prefix上的这些向量。

对实数定义的标准全词表softmax、有限logits、\(|\mathcal V|\ge2\) 和固定温度 \(a>0\)，
\[
p_\theta(y_t\mid s_t)=
\frac{1}{1+\sum_{v\ne y_t}
  \exp((\ell_\theta(v;s_t)-\ell_\theta(y_t;s_t))/a)}
<1 .
\]
因每个竞争项严格为正，有限logits不能让该概率等于1。greedy完整命中只需要排序条件，并不需要概率1。只剩一个允许token或用负无穷mask的情形不属于上述有限全词表假设；温度0的greedy也不应代入这个softmax式。

## 4. 标准AR采样：路径NLL控制成功概率

对每一步从上述全词表条件分布采样的协议，完整事件
\(Y_{1:T}=y\)且第T步停止的概率为
\[
P_\theta(y\mid x)=\prod_{t=1}^{T}p_\theta(y_t\mid x,y_{<t}),\qquad
\mathcal L_{\rm path}(\theta)=-\sum_{t=1}^{T}\log p_\theta(y_t\mid s_t).
\]
这是条件概率链式法则，不要求各token无条件独立；目标中的EOS和无提前EOS使“指定轨迹”同时规定了终止时刻。

因此 \(P_\theta(y\mid x)=\exp(-\mathcal L_{\rm path})\)。若能证明
\(\mathcal L_{\rm path}\le B\)，则成功概率至少 \(e^{-B}\)；要使其至少为 \(1-\delta\)，充分条件为
\[
\mathcal L_{\rm path}\le-\log(1-\delta),\qquad 0<\delta<1.
\]
若只控制平均token NLL不超过b，所得下界是 \(e^{-Tb}\)，不能省略T。仅观察到一次采样命中，也不能推出上述某个高概率下界；有限全词表logits会给每条有限合法轨迹正概率。

若每一步均有margin至少gamma，则上述softmax式还给出
\[
P_\theta(y\mid x)\ge
\left[1+(|\mathcal V|-1)e^{-\gamma/a}\right]^{-T}.
\]
这是概率下界，不是必达证明；有限gamma与正温度下，每步仍可能采到其他token。对可见文本的轨迹集合，成功概率是互斥轨迹概率之和，不能把其中一条的概率冒充整个集合的概率。

这些结论未覆盖beam search、top-p/top-k、工具调用或隐藏随机路由。它们会改变选择规则、条件分布、可用词表或所需状态；必须先重建其准确概率/状态模型。不能将普通greedy margin、原softmax路径NLL或一次固定路由前向直接套到这些协议。

## 5. 局部参数场：多不等式的最小Q能量

固定当前参数theta0和全部teacher prefixes；假定每个margin在所用参数邻域可微。本节取gamma>0，因此不需要把离散tie rule放入QP。把有限离散化参数增量记为 \(\Delta\in\mathbb R^n\)，给定对称正定 \(Q\succ0\)。以i索引所有 \((t,v)\)，令
\[
a_i^\top=D h_i(\theta_0),\quad
b_i=\gamma-h_i(\theta_0),\quad A=(a_i^\top)_i.
\]
局部模型是
\[
\min_\Delta \tfrac12\Delta^\top Q\Delta
\quad\text{s.t.}\quad A\Delta\ge b. \tag{1}
\]
答案只指定目标索引，构造A和b仍需当前模型的完整前向及相应导数。一般不保证该多面体非空。有限维可行时，Q正定使(1)有唯一最优增量；这只是在给定线性化与metric下的选择。

设slack \(s=A\Delta-b\)。线性多面体的法锥条件给出必要且充分的KKT：
\[
Q\Delta-A^\top\lambda=0,\quad s\ge0,\quad\lambda\ge0,\quad
\lambda_i s_i=0 .
\]
乘子可因行依赖而不唯一。若候选active set I的行独立，令
\(G_I=A_IQ^{-1}A_I^\top\)，则
\[
\lambda_I=G_I^{-1}b_I,\quad
\Delta=Q^{-1}A_I^\top\lambda_I,\quad\lambda_{I^c}=0.
\]
只有另行核验 \(\lambda_I\ge0\) 及所有inactive约束也可行，才得到KKT解。秩亏时需求 \(G_I\lambda_I=b_I\) 并确认存在非负乘子；某个伪逆解不自动满足此条件。未知active set仍须求解，不能从最终答案直接读出。

对任何可行Delta和任意非负lambda，(1)的原始—对偶gap为
\[
\tfrac12\|\Delta-Q^{-1}A^\top\lambda\|_Q^2+
\lambda^\top(A\Delta-b)\ge0 ,
\]
其中对偶目标是 \(b^\top\lambda-\tfrac12\lambda^\top A Q^{-1}A^\top\lambda\)。
这个可计算gap只认证固定线性QP；它不认证非线性模型。空active set对应Delta=0，还须检查 \(b\le0\)。

## 6. 线性可行之后，还需验收实际非线性输出

设真正安装后的参数变化为 \(u=\theta_{\rm installed}-\theta_0\)；F64加法后F32存储等实现会使u不同于提案Delta。若margin梯度在该线段上有明确的Lipschitz界Li，则
\[
h_i(\theta_0+u)\ge h_i(\theta_0)+a_i^\top u
                   -\tfrac{L_i}{2}\|u\|^2 .
\]
所以充分条件是每个实际线性slack满足
\(a_i^\top u-b_i\ge L_i\|u\|^2/2\)。
仅有 \(A\Delta\ge b\) 不足；安装误差与二阶余项都可能破坏约束。少数有限差分点也不能给出整段、更不能给出整球的Li界。

若不能给出这些解析界，至少应在实际安装后，对原来全部teacher prefixes重新计算全词表，并验证
\[
\ell_{\theta_{\rm installed}}(y_t;s_t)-
\max_{v\ne y_t}\ell_{\theta_{\rm installed}}(v;s_t)\ge\gamma
\quad(t=1,\ldots,T),
\]
同时核对tokenization、EOS、最大长度和解码状态。满足这些实际margin时，第2节归纳适用于被核验的确定打分协议；不能只检查目标token概率增加。

teacher-forced批处理与逐步KV-cache解码可能采用不同浮点计算路径。因此验收须与实际decoder的状态、位置和打分语义一致；若换了路径，需要另证误差界。若已证明每步每个logit的计算误差绝对值不超过eta_t，那么测得margin至少 \(\gamma+2\eta_t\) 才可据此保证参考margin至少gamma。没有该界，浮点数值诊断不能冒充理想实数模型的严格证明。

逐前缀扫描全词表最大竞争者，可以避免保存全部不等式，但没有免去计算、读取或有证据地排除竞争者的成本。若使用筛选active set，仍须检查全部未入选约束，或给出能覆盖它们的有效界。

## 7. 观测规模、FBSDE归属与当前实验边界

共有 \(q=T(|\mathcal V|-1)\) 个margin不等式，显式A有qn个标量。词表大小50304时，q=50303T；T=256时是12877568个约束。这是该显式表示的规模，不是所有算法的计算下界。结构化JVP/VJP或流式检查可能降低存储，但导数、词表竞争、真实前向、通信与未通过验收的成本仍要计入。

无限维parameter field还必须指定函数空间、观测导数的有界性以及Q的有界/强制正定条件。这里的有限维存在唯一性与active-set公式不能未经证明直接搬到任意函数空间。

[既有两行全参数实验协议](../full_parameter_inverse/PROTOCOL.json)固定两个校准上下文中的label log-prob，研究其二维局部逆。它没有构造某个完整答案的全部teacher prefixes，没有覆盖每步全部竞争margin或EOS条件；其两行J也不是这里的A。即使两坐标达到目标，仍不能推出完整greedy答案、标准采样高成功率或一般文本任务已求解。

最终答案提供的是目标轨迹、排序不等式或概率事件。它本身不指定value终端函数、costate终端梯度、参数metric或最优控制动力学。要把它写入FBSDE，仍须先选择这些对象，并说明终端损失/约束乘子怎样由任务构造；再解该已指定的控制或逆问题。不能把“知道答案”直接等同于“知道完整FBSDE终端条件且唯一识别权重”。这一归属与本目录前述局部逆问题证明一致。


