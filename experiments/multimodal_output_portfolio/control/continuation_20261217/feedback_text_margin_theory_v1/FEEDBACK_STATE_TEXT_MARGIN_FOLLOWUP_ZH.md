# 从八个根锚到训练反馈状态：有限覆盖、仿射可行性与实际 F32 边界

状态：仅既有 Git 原件身份/JSON 读取、源码复核与手工数学；没有新 forward、求解、模型 import、候选 AST 或实验。
本页是已完成 margin 实验之后的独立补充，不改变原 CE∧B、四臂四轮、γ=1/256、head 半径8、资源或已冻结源码。
任何新实现仍须另封源/计数/预算并由 ROOT 审阅；这里没有执行授权或预填成功。

## 1. 实际证据范围

实际 verification：4f4b994e092cda150e04506b45777e75d07d5be9，139501 B，
SHA256 8876f449035d623ee17cbbd35b25f7d2e311761f2939c4dfbeb1eca6a063d4a9。
实际 parent：39c99fe7a3e001407ab9388717aea15242bff2f6，10479 B，
SHA256 e094ad16407aef7de1d99832ddc3f1439cd4ff68941da02813056a4d7a6d5656。
两原件已独立全字 Git/hash 核同；本页读 parent passed、source bindings 与 verification 全16轮字段，未重跑其检查。
其 model/worker SHA 精确对应 d04a0e3519fa555361b0de2bdd6708120834cbaa / f68d986eab4690f0190275914694321b2f8c6361；
codec/tree 仍为 1e6ede5207f0a41ab642e5d551460e025e1b5f97 / a7a224d1490d709f61f760cd1213bbcb05403793。

报告明确 16 repair applied、0 rejected、400 lstsq、256 次 root initial/head/decode、0 次新增完整 tree。
三 gated 臂首轮均 commit，text 固定 μ 从 0 升到 \(4356731/6263400\)。
joint/static 后三轮 text 增量 \(-1/6132\)、CE 门 false，故 hold；
factorized 后三轮 text 增量 0、另三模态增量正、CE 门 true，仍按原 B hold。
这说明实际 root 完整目标核对不等于反馈状态的完整目标核对。
本页没有读取所有新完整 tree 原字，不从汇总命名具体失败路径、冲突样本或其 margin。
原 parent 的 passed 是阶段合同通过，不是全部 proposal 接受，更不是全局 NDU 最优。

## 2. 真实 head 与两种特征

每槽 \(r\) 的 head 为 257 个仿射行，\(\Theta_r\in\mathbb R^{257\times17}\)，输入 \(z=(x,1)\)，\(x\in\mathbb R^{16}\)。
实际 model.head 先构造
\[
 x(h,\sigma)=\begin{cases}h,&\sigma=0,\\
 \tanh(h+\sigma d),&\sigma=\pm1,\end{cases}
 \qquad d_i=(2i-15)/240,                                      \tag{1}
\]
再执行原 F32 linear；非零 innovation 的输入不是 \(h\)，也不是简单的 \(h\pm d\)。
锚应区分 base-state words、innovation、private-feature words；最终 probe 仍调用原 head(base-state,0,innovation)。
若将 private feature 再当 base-state 传非零 innovation，就二次变换并检查了另一输入。

冻结一次 post-soft \(\theta_s\) 的所有非 text 参数，只编辑 text head。
根 \(h_0\) 不变；一阶 \(h_1=\mathrm{advance}(h_0,a,\mathrm{feedback}(\mathrm{decode}(\mathrm{emit}_a)),1,mask)\)
在 \(a=\mathrm{text}\) 时一般随 head 编辑改变。
因此 soft text 生成的旧 \(h_1\) 不能无证明地当新候选真实到达的固定锚；只有 static 臂完全忽略 feedback。

## 3. 三个 root view 的 57/73 覆盖

固定原 H=2、四请求及73规范路径。八个 context 的目标为原 train bytes；选择与算法参数不能由 eval 决定。
**命题一。** 若每个 context 的 \((h_0,\sigma)\)、\(\sigma=0,\pm1\)，均通过实际 F32 legal-margin 与 target-free codec 的完整目标核，
则每 context 至少57条路径的最终 text 为目标，故 \(Q^\mu_{\rm text}\ge57/73\)。

**证明。** 初始 text 从未覆盖的路径为 \(1+6+36=43\)。
首动作为 text 后 STOP 的两条，以及首 text 后接三个非 text 模态的 \(2\cdot3\cdot2=12\) 条，都保留首 text 输出。
三种 root view 覆盖 \(43+2+12=57\) 条；另16条最后动作是 text，不在保证内。其质量非负即得下界。□
相对于本次首轮后的旧均值，精确手算
\[
 57/73-4356731/6263400=533869/6263400>0.                       \tag{2}
\]
满足命题一足以严格提高当前训练 text μ，仍不保证 CE 或其他三模态门。
未来旧 text μ≥57/73 时此改善推论不再成立；也不能推断当前其余16条全错或这组新约束一定可行。

## 4. 用条件一致的反馈锚覆盖全部73路径

只在同一次冻结 \(\theta_s\) 上构造下列有限对象，不使用 eval 或新采样。
对每个 context，目标文本为 \(t\)，先用原 codec 解码其严格有效 bytes 并形成原16维 feedback \(o_t\)。
对首动作 \(a=0\)（text），定义 \(h^*_{1,0,\pm}=\mathrm{advance}_{\theta_s}(h_0,0,o_t,1,mask)\)。
对 \(a=1,2,3\)，使用冻结 numeric head 在 \((h_0,\sigma)\) 的实际 emit/decode/feedback 定义 \(h^*_{1,a,\sigma}\)。
这些 numeric 首发不读取 head0；text 分支的 \(h^*\) 是“此前已输出目标”的条件状态，不冒称当前 soft 实际状态。
两 text 符号在目标 bytes 相同后产生相同 feedback；可以按实际 words 去重，但不能先假设其他状态也相同。

锚集合取三种 root view，加所有 \(a=0,\ldots,3,\sigma=\pm1\) 的 \((h^*_{1,a,\sigma},\sigma')\)、\(\sigma'=\pm1\)：
每 context 最多 \(3+8\cdot2=19\) 个 head 输入，八 context 最多152个。
目标前缀只在训练约束侧列合法竞争者；实际 tree.build_tree 仍不接 target。

**命题二。** 若同一最终 F32 checkpoint 只改 head0，且以上全部锚都经原 actual head/codec 严格核为完整目标，
则原 H=2 完整树的73条规范路径最终 text 均为目标。

**证明。** 根三种 view 保初始 text 和首 text 为目标。
首动作非 text 时，冻结 head/初始 h 保持其实际反馈和 \(h_1^*\) 相同；
首动作为 text 时，已证明的完整目标 bytes 给出同一原 codec feedback，故实际 advance 逐字得到所列 \(h_1^*\)。
末动作为 text 时由对应锚得目标；末动作为非 text 或 STOP 时保留已经证明的 text。归纳覆盖所有路径。□

关键是 first-text 输出被完整核定后才有反馈一致性，不是把 teacher forcing 的状态无条件当部署状态。
有限 F32 相同输入/同实际算术契约是逐字一致的前提；跨 ABI 重算不能只凭实数相同假设字相同。
所有 text 锚成功只给 \(Q^\mu_{\rm text}=1\)。它不保证 numeric、CE、eval 或自然总体改善。
而且一旦 text μ=1，原 B 在后续轮仍要求严格 text 上升，就不可能再通过；本页不为此放宽门。
更长 horizon 需要进一步闭合依赖的反馈树，19/152 计数不外推。

## 5. 17维仿射容量：秩拒绝不等于不等式不可行

对固定的实际 private 特征 \(z_a=(x_a,1)\)、槽 \(r\)、目标 \(y_{ar}\) 和目标前缀合法集 \(A_{ar}\)，仍使用
\[
 (\Theta_{r,y_{ar}}+\Delta_{r,y_{ar}}-\Theta_{r,j}-\Delta_{r,j})^\top z_a
 \ge\gamma,\qquad j\in A_{ar}\setminus\{y_{ar}\},             \tag{3}
\]
以及 \(\Theta+\Delta\in[-4,4]\)、合并 head 编辑 \(\|\Delta\|_F\le8\)。
特征和非 text 参数冻结后，这是凸可行性/最小范数编辑问题。原235行 margin 证明的 KKT/Farkas 范围沿用，不把失败求解当不可行证明。
每约束只有两个17维类别行；不能把418171约束乘全部109225变量构造成稠密矩阵。

旧实现用更强的 \(Z\Delta^\top=T-Z\Theta^\top\)，并要求每槽 rank(Z)=active_rows。
三个 root view 的初始槽有24行；rank(Z)≤17，原要求必拒。
全反馈集合初始槽有152行，同样必拒；这是旧充分构造的范围，不是 (3) 的不可行性结论。
即使强等式秩亏，它的实数一致性条件也只是
\((I-ZZ^\dagger)(T-Z\Theta^\top)=0\)，还需盒/半径；满行秩只是一种保证任意 RHS 可解的充分条件。
新不等式方案不能仅删 rank 检查就把 lstsq 当已解出凸问题，仍须全部实际约束验证。

例如任意多条完全相同的 \(z=(0,\ldots,0,1)\) 都要求同一类别，适当正 bias 可满足正 margin；行数大于17并不造成不可行。
反之，同一 \(z\) 的两个目标互为合法竞争者，正 margin 相加得到 \(0\ge2\gamma\)，必不可行。
更多锚也可能有凸包或共享类别循环冲突。只有真实约束/可行界才能判断，不能由“16+1维”单独认定成功或失败。
必须保持原合并半径和所有未编辑 words；事后缩放/clamp 会改变 margin，须重新核，不自动补充半径。

当前八个固定目标含 EOS 共123槽、合法竞争约束22009。
三个 root view 是369槽/66027约束；全19种 view 的保守上界是2337槽/418171约束。
这些是源码结构和固定目标长度的手工计数，不是已执行的工作量或原600秒可行保证。
可行求解只能采用事前有界的分槽/稀疏或约束生成方法，固定迭代/工作/共享 deadline；超限返回未通过，不继续搜索。
已有25次小等式 solve 的实际成本不能外推为这些不等式问题的成本。

## 6. 根邻域的条件鲁棒界

固定最终实际 F32 系数，令理想精确点积
\(m_{yj}(x)=(w_y-w_j)^\top x+b_y-b_j\)。
实际 kernel logits 为 \(\widehat\ell_c(x)=w_c^\top x+b_c+e_c(x)\)。
设一个明确邻域内 \(|e_c(x)|\le E\)，且 \(\|x-x_0\|\le\rho\)，则
\[
 \widehat\ell_y(x)-\widehat\ell_j(x)
 \ge [\widehat\ell_y(x_0)-\widehat\ell_j(x_0)]
      -\|w_y-w_j\|_*\rho-4E.                               \tag{4}
\]
证明：实际根间隔与精确根间隔相差至多2E；精确线性间隔变化由对偶范数控制；新实际间隔再减2E。□
若右端严格为正，则该邻域仍选择目标；若要保持实际 margin≥γ，则右端须≥γ。
沿每个目标前缀验证其原合法竞争者，才可归纳得到完整目标 UTF8/EOS，不是只核第一 byte。

在 \(\|\cdot\|_\infty\) 下，盒内有 \(\|w_y-w_j\|_1\le128\)。
仅在理想 \(E=0\) 情况，根 margin≥1/256 配 \(\rho<2^{-15}\) 是一个保守充分条件；
当前没有为 TF.linear 提供统一 kernel 误差 E，因此这不是已经由实际算术证明的真实根邻域。
实际有限锚可直接比较其 F32 logits 的精确整数 words，避开对 E 的臆测；未观测邻域仍需有效的算术/范围证明。
此外 (1) 自带额外 tanh，不能以 \(\|d\|_\infty=1/16\) 当作 \(\|x(h,\pm1)-h\|_\infty\)；
根与反馈状态的距离必须从同一真实特征或有效界取得，不能由 hashes 或均值质量倒推。
本页不预填任何 \(\rho,E\)、实际冲突集合或邻域覆盖率。

## 7. 与原 CE∧四质量门同时成立的条件

纯 head0 编辑后，numeric 的 μ 变化仍只能发生在“首 text、末 numeric m”的4/73路径，故相对 soft 有 \(|\Delta Q^\mu_m|\le4/73\)；
这是最坏上界，当前报告的微小 numeric 增益不能靠它保住。
joint 的首 text 反馈还会改变后续 h、policy counts 和 STOP 概率，因此不能由 text 变好推出相同联合 law 下的 CE 变好。
固定 μ 的结构覆盖与实际 policy 的风险评价必须分开。

在 static 臂，若全部73条 text 达到目标，纯 head 编辑不改 h、numeric、policy counts、合法性或费用；
每条 text 质量相对 soft 不降低，所以同 count law 下联合 reward 逐点不降低、真实 entropic CE 不降低。
若另外 old text μ<1、soft 的三个 numeric μ 都严格高于 old，则内容交集也成立。
这些是充分条件，不是从目前实际报告推出的 soft 条件；实际严格 Q32/区间 CE 门仍须原样核，不预填 true。
对非 static 臂，也可在独立证据保证所有 numeric/policy/费用不变时使用相同单调性，但不能忽略真实反馈变化。

任何新提案最终仍走原完整 target-free tree、真实序列化/解码、CE 区间及固定 μ 四严格门。
求解器可行、邻域界或根覆盖不是替代接受器；未通过时保留原 proposal/hold 与费用，不挑 eval 目标、不追加外层尝试。

## 8. 最小实现合同与下一数据要求（没有新实现）

- 固定本轮 post-soft/checkpoint、8 train 来源和目标 bytes；预先选择三个 root view 或完整19-view方案，不能看 eval 后变更。
- 锚包含 base-h、σ、private x、mask/remaining、前缀来源与其“实际/条件一致”标记；actor/tree 接口仍无 target。
- numeric 首发经原 emit/decode/feedback；teacher text 仅用于训练条件构造，最终必须由实际 text 输出逐字兑现。
- 分槽建立合法不等式，稀疏使用两行17维系数；给定共享 deadline、bit/iteration/work/内存上限，超限如实拒绝/未收敛。
- 不要求 active≤17 作为不等式可行性条件；也不把低秩、失败 lstsq 或有限迭代当不可行的数学证明。
- 暂存全部编辑，原非text参数和 text tail 逐字不变；合并半径8、盒[-4,4]与实际 F32 margin 一次完整核，不 clamp/先装后补。
- 所有新 initial/head/advance/codec 调用逐项记账，包括条件锚构造；“完整tree未增加”不能掩盖额外神经或解码调用。
- 原 proposal 单件32768B、阶段96MiB及600秒/1GiB均不放大。152个16维F32特征本体9728B，若原字/hex全保存会改变元数据占用，必须重新给完整形状预算。
- 若仅保存 hashes 而不保存特征/参数/原soft checkpoint，须继续明确外部不能独立重算全部 margin 与 edit norm；不能把 hash 当数值重建。
- 新源、选择规则、失败 fallback 与收件合同需另审；本页不承诺152锚或新优化在原资源内全部完成。

下一步应先接 ROOT 已取得的新 tree 原字，核实际 terminal-text 来源、质量和相应公开状态，再给固定训练状态集合。
可以使用该轮训练原件分析有限可达状态；不得把尚未接收的路径、h、logits 或失败冲突填成观测。
这种分析可支持新的事前训练提案，但不得用 eval 来选择 γ、半径、锚子集或 acceptance thresholds。

来源：本页第1节两实际原件；model d04a0e3519fa555361b0de2bdd6708120834cbaa；
codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97；tree a7a224d1490d709f61f760cd1213bbcb05403793；
已有最小编辑证明837ef47db7810e74571ea3d55f6ab50ea3945012。
本页重新读取实际 head/advance、repair/text_probe、codec feedback 与完整tree相关定义；未执行它们。
