# 离散 UTF-8 边界感知的有界最小 head 编辑
状态：定理、手工推导与候选接口；没有执行求解器、模型、候选源码或新实验。
本文推导后继 proposal 的设计并核新版本接入；不覆盖旧冻结源、四臂树、接受门或既有原件。

## 1. 原件、问题和严格适用域
固定模型为 91620b4daa31f7d36a7846b03a01f93424516f66；文本 codec 为 1e6ede5207f0a41ab642e5d551460e025e1b5f97。
完整树为 a7a224d1490d709f61f760cd1213bbcb05403793，原 worker 为 0060823f7dfd25f9e9af89a942f0e983f0ba6d45。
最终待运行候选 model 为 d04a0e3519fa555361b0de2bdd6708120834cbaa，worker 为 f68d986eab4690f0190275914694321b2f8c6361；本次已全文静读及逐字正反差分核。
实际 parent / manifest / verification 分别为 6c18065c9c753fc95e56330861d5b7ff32310333、cc78e2e454c019b8eab5ccfdee802baafb94dcbe、a4bd652b738bf9d422a9ab3c5211ad55246b3dc2。
本次只读取这些 Git 原文并核身份、JSON 字段及源码关系，没有独立重评分全部未保存路径 bytes。
原 verification 记录：16 次 CE 门通过，12 个 gated 提案全部 hold，4 个 ungated 提案 commit；每次 text 的固定 μ 增益为 0。
其 text 的 before/after 均为 0，所有规范路径结构 complete；ungated 第四轮 audio 增益为 −4962233/40130949686400000。
质量均值为 0 不意味着 bytes 未变，也不证明具体哪个 logit margin 造成停滞；需要新提案保存实际锚点 logits。
模型的 head0_w 形状为 (16448,16)，head0_b 为 (16448,)，即 64 个槽、每槽 257 个类别、每类别 17 个仿射系数。
根发射 private=h；innovation 为 ±1 时 private=tanh(h+σδ)，δ_i=(2i−15)/240。后者不是根锚的同一个输入。
初始各槽 EOS bias 为 0.5；这不是实际 EOS 对合法目标的测得优势，尤其首槽 EOS 根本不合法。
原 propose 对完整 soft surrogate 求一次梯度，scale=(1/8)/max(1,‖gradient‖)，再逐参数 F32 更新并裁入 [−4,4]。
未舍入实数更新的范数不超过 1/8；最终 F32 的真实位差不能直接继承这个精确范数断言。
新顺序应为 θ_old → 原 soft candidate θ_s → 仅 head0 修正 θ_c → 原完整实际 CE∧四质量门。
修正不能替代原共享/数值提案；也不能在接受门之后改变 checkpoint、重选锚或追加外层尝试。

## 2. 冻结锚和目标前缀的凸约束
取事前固定的八个 train context；不得用 eval 选择 context、目标、margin、半径或停止规则。
锚必须从本轮 θ_s 的实际 initial 输出取得，记 x_a∈R^16、z_a=(x_a,1)，在内存冻结同一 F32 张量、mask 和来源；是否持久保存原 words 须与仅保存摘要分开。
θ_s 的 adapter/flow/policy/numeric heads 在 head 编辑期间固定；因此根锚不因该编辑改变。
令 B_{r,j}∈R^17 为 θ_s 在槽 r、类别 j 的权重与 bias，D_{r,j} 为编辑量。
目标是既有 bank 的严格 UTF-8 bytes t_a，长度 1..63；先按目标前缀调用原 utf8_allowed/utf8_step。
对 r<|t_a|，目标类别 y_{ar}=t_a[r]；r=|t_a| 时 y_{ar}=256；EOS 后不加约束。
第 63 槽由 codec 强制 EOS，不需要分数约束；当前八个 train 目标最长 24 bytes，不触及该退化槽。
设 A_{ar} 为这个目标前缀下的原合法集合；要求 y_{ar}∈A_{ar}，对每个 j∈A_{ar}\{y_{ar}}：
\[
 (B_{r,y_{ar}}+D_{r,y_{ar}}-B_{r,j}-D_{r,j})^\top z_a\ \ge\ \gamma_{arj}>0. \tag{1}
\]
这里是固定特征上的真实线性 head 约束；没有把 target 或 teacher prefix 加入部署 actor 的输入。
前缀只用于训练时列出原 decoder 会比较的类别。实际生成仍由原 target-free codec 和实际 logits 决定。
将所有被编辑槽系数展平为 d，(1) 写为 A d≥b，b_{arj}=γ_{arj}−(B_{r,y}−B_{r,j})ᵀz_a。
一行 A 只有两组相反的 17 维 z_a；不能构造“样本×全模型参数”的稠密矩阵。
固定不编辑的系数必须保原 words；对其余坐标定义 l=−4−B、u=4−B，故 0∈[l,u]。
最小编辑问题为
\[
 v_*=\min_{Ad\ge b,\ l\le d\le u}\frac12\|d\|_2^2. \tag{2}
\]
margin 数值、是否编辑 bias、槽范围、变量顺序和半径均是新版本算法输入，必须在运行前冻结。
没有 λ_soft 或 CE 梯度出现在 (1) 的正确性条件中；它们只决定已冻结基点 θ_s。

## 3. 存在性、唯一性、KKT 和可行性障碍
命题一：若 (2) 的可行域非空，则其紧致性保证存在，严格凸目标保证唯一最优 d_*。
其最优性等价于存在 λ,α,β≥0 满足原可行性及
\[
 d_*-A^\top\lambda-\alpha+\beta=0,\quad
 \lambda^\top(Ad_*-b)=0,\quad \alpha^\top(d_*-l)=0,\quad \beta^\top(u-d_*)=0. \tag{3}
\]
证明：多面体法锥由活跃线性约束的法向锥生成，给出必要条件，不要求每个饱和盒面都具有严格 Slater 点。
反之，任意可行 e 有 d_*ᵀ(e−d_*)≥0；展开平方得目标差至少 ‖e−d_*‖²/2，故充分且唯一。
令 C=[A;I;−I]、r=[b;l;−u]。线性 Farkas 择一式给出不可行当且仅当存在 w≥0、Cᵀw=0、wᵀr>0。
数值求解器“达到迭代上限”不等于发现该不可行条件；应记 unknown 或未收敛，不得据此声称没有可行编辑。
若另要求编辑半径 ‖d‖≤R，且 R≥0 已固定，则可行当且仅当 (2) 可行且 2v_*≤R²。
这是额外 edit 半径；它不是原全模型 STEP=1/8。事后缩放 d 或 clamp 并不保持 (1)，必须重新核全部约束。
若坚持旧到新总步半径 R_total，令 s=θ_s−θ_old，分 text/other，则必须满足
\[
 \|s_{\rm text}+d\|^2\le R_{\rm total}^2-\|s_{\rm other}\|^2. \tag{4}
\]
右端负即无可行修正；这是一项平移球约束，不能把 R_total 偷换成独立 head 半径。
最小编辑目标仍凸，但 (3) 的纯多面体 KKT 和线性 Farkas 必须相应加入球的法锥，不能直接照搬。

### 3.1 可直接核对的必要条件
若某目标相对合法竞争者的旧优势为 −g，所需正 margin 为 γ，则 Cauchy–Schwarz 给出
\[
 \|d_r\|_F\ge\frac{(g+\gamma)_+}{\sqrt2\,\|z_a\|_2},\qquad
 \|d\|_2^2\ge\sum_r\max_{a,j}\frac{(b_{arj})_+^2}{2\|z_a\|_2^2}. \tag{5}
\]
证明：该约束的两行块系数合范数为 √2‖z_a‖；各槽的参数块互不重叠，平方下界相加。
若只允许改目标行，分母改为 ‖z_a‖；如果 bias 不允许改，z 改为对应可编辑子向量。
盒内两个完整类别的最大分数差不超过 8‖z_a‖_1；要求超过它必不可行，但不超过它仍不保证联合可行。
同一槽、同一 z 若两锚要求互为合法竞争者的不同目标，并各有正 margin，相加即 0≥γ_1+γ_2，矛盾。
因此增加 ±1 或反馈锚可能使问题无解；锚数小于特征维数本身不是实际秩、盒内可行或小半径证明。

### 3.2 一个充分的实数见证和它的范围
对单槽 n≤8 个锚，令 Z 的行为 z_aᵀ。若 Z 满行秩，可指定目标分数 γ、其余分数 0 的矩阵 T。
\[
 D^\top=Z^\top(ZZ^\top)^{-1}(T-ZB^\top) \tag{6}
\]
使所有目标 margin 为 γ；若同时核 B+D∈[−4,4] 及半径，则是 (2) 的可行见证。
它只在这组更强的等式约束中最小范数，不一定是原不等式问题的最小编辑。
秩亏、病态 Gram、有限精度逆或盒饱和不能用“8<17”掩盖；式 (6) 不要求实现直接求逆。

## 4. 从理想约束到实际 F32 / UTF-8 输出
命题二：固定某一锚的实际 64×257 有限 F32 logits；若沿目标前缀，每个有竞争者的槽目标分数严格大于全部合法竞争者，则原 codec 输出恰为目标 bytes。
证明：首槽合法且非 EOS；若前 r 个 byte 相同，双方 grammar state 与剩余槽相同，故比较集合正是 A_{ar}，严格优势选中目标；归纳到 EOS 后原 codec 终止。
第 63 槽强制 EOS 不依赖 logits；当前目标长度≤24 时普通 EOS 槽亦必须满足约束。
平局最小 token ID 规则可放宽某些目标的非严格不等式，但本方案统一正 margin，不依赖有利平局。
F32 logits 转为 Python float 不改变每个 F32 数的精确值；其顺序比较可直接支撑上述归纳。
对正有理阈值的差值比较，应按两 F32 words 的精确有理值核，或采用已界定的有向误差；不可用未声明的浮点相减误差当作严格余量。
设理想系数 B'=B+D，实际系数 \widehat B=B'+E 仍在 [−4,4]，每系数 |E|≤ε_w；实际锚与理想锚的坐标差≤ε_x，两个特征都在 [−1,1]^16。
若每个实际 kernel logit 对其实际系数/锚精确点积的误差≤ε_eval，则
\[
 \widehat\ell_y-\widehat\ell_j
 \ge (B'_y-B'_j)^\top z
      -34\epsilon_w-128\epsilon_x-2\epsilon_{\rm eval}. \tag{7}
\]
证明：两个 17 系数行的舍入误差贡献≤34ε_w；实际盒内两行的 16 个非 bias 系数差的 L1 范数≤128；最后两个 logit 各减 ε_eval。
根锚在纯 head 编辑前后相同，故在同一次冻结数值接口中 ε_x=0；跨 ABI、重算或共享参数改变时不可自动置零。
理想系数在 [−4,4] 内且直接正确舍入为 F32 时，每系数 ε_w≤2^−23；多级舍入、求解误差或再裁剪必须另界。
式 (7) 的 kernel 误差前提不能由 “CPU/torch.float32” 推出；本次没有逐指令证明 TF.linear 的实际累加方式。
因此可实现首版应保存参数 words 并在最终序列化身份下重新核实际锚 logits / 原 codec，报告有限锚验证，不假报全局算术误差界。
最强且不新增 decoder 的复核是：既有完整 tree 评价中，各根 text payload 的 bytes/SHA 与训练目标严格相等。
该复核仍在 evaluator 侧；不能把目标传给 tree.build_tree 或改 target-free emission。
若数值求解输出满足理想约束而最终 F32 不满足，应保存违例及修正结果并按事前规则失败/hold；不得把理想解作为实际输出。

一个不依赖浮点相减的实现选择：把有限 F32 word 的 sign、指数 e、fraction f 转为其值乘 2^149 的整数。
e=0 时整数为 signed(f)；1≤e≤254 时为 signed((2^23+f)·2^(e−1))；e=255 拒绝，正负零均为 0。
因此 γ=2^−8 的实际 margin 可精确核为整数差≥2^141；编辑半径 R=8 可核 Σ(new_units−soft_units)²≤2^304。
25 槽的 109225 个盒内系数差绝对值≤8，平方和整数小于 2^321；这只是位宽推导，没有运行算术或求解器。
这类大整数和有理分母在 JSON 中用十进制字符串；它严格核实际 F32 编辑，不证明 F64 等式求解最优。

## 5. 实际树给出的 43/73 下界和 4/73 影响范围
本节固定原 H=2、四请求、73 条规范路径及不依赖 policy 的均匀 μ；引用 tree 的 initial/current/terminal 列表更新。
在每个 context，初始 text payload 留存的路径恰为：

- 根 STOP：1 条；
- 首动作为三个非 text 模态之一、σ∈{−1,+1}，随后 STOP：6 条；
- 两个动作都为非 text、两次 innovation 各两值：36 条。
其余路径至少一次覆盖 text；合计保留数为 1+6+36=43，不受实际 policy count 是否为零影响。
记新根文本质量为 q^root_a∈[0,1]。其余所有实际文本质量非负，故
\[
 Q^{\mu}_{text}(\theta_c)\ge {43\over584}\sum_{a=1}^{8}q^{root}_a. \tag{8}
\]
若八根都通过命题二而生成完整目标，则各 q^root_a=1，故新均值至少 43/73。
当前原 verification 的每个旧/soft candidate text 均值为 0；由 584 项非负，旧每项也为 0。
因此在这个实际零值前提下，完整八根目标匹配足以给严格 text 增益；无需把根 logits 保证外推给 ±1 或反馈锚。
对未来旧均值非零的轮次，只有原均值小于 (8) 的下界时能据此直接推出严格提升；否则仍可能退步。
相对于 θ_s，纯 head0 修正不改 h0、numeric heads、初始 numeric payload 或首动作为非 text 的反馈。
一个 numeric 模态 m 的终端 payload 只可能在“首动作 text、第二动作 m、两次符号各两值”这 4 条路径变化。
所以不依赖反馈连续性的保守界为
\[
 |Q^\mu_m(\theta_c)-Q^\mu_m(\theta_s)|\le4/73,\qquad m=1,2,3. \tag{9}
\]
这是有限树的路径覆盖界，不是误差预计值；本次原数值增益远小于该上界，不能据它声称保住三模态严格增益。
static 臂的 advance 完全忽略 observation，因此上述变化集合也消失：它的三个 numeric μ 值与 θ_s 完全相同。

### 5.1 同时保留四质量门及真实 CE 的一个条件命题
假定 static 臂旧 checkpoint 的 text μ<43/73（当前首轮旧值为 0），当前 soft candidate 的 text μ 为 0、其他三 μ 比旧点严格提高；修正只编辑 head0，最终八根匹配完整目标且全树正常完成。
则 text 由 (8) 严格改善，其他三 μ 逐字不变，故原四质量交集成立。
此外该臂所有 h、合法动作、policy words/counts 和每条费用不变；每条新 text 质量≥旧 soft candidate 的 0，joint_quality 对四质量逐坐标单调。
故每个 leaf 的新净收益不小于 soft candidate，且同 count law 下 E exp(−R) 不增，真实 CE 不降。
Q32 ties-even 量化也单调；但新一次严格区间算法的数值下界未在这里重算，不能据真实单调性预填实际 CE 门通过。
仍需由原 improvement 的严格 2^−32 补偿门对原件做验收；本文没有新增替代接受规则。
若不是 static，(9) 所示 feedback 影响及相应 policy 改变都可能破坏以上单调性，完整 CE∧四 μ 交集必须重新实际计算。

### 5.2 一个不可绕过的负例
若从原旧模型直接“只编辑 head0”而替换整个原 soft proposal，则 static 臂三个 numeric μ 全部不变，原严格三项增益必为 0，所以不可能 commit。
原初始化还把 flow1_w[:,21:37] 置零；因此其它臂在这个特定初始点也有同样的首轮非文本不变障碍。
这些是实际源结构造成的条件结论，不是说任意训练后的非 static 模型都与文本反馈无关。
修正应叠加原数值/共享提案；三模态门不可降低或改成非严格以绕过这个障碍。

## 6. 为什么冻结锚保证不能覆盖共享反馈状态
在同一最终系数 B_c 下，若实际 margin 在锚 x 为 ρ>0，另一个特征 x' 满足 ‖x'−x‖∞≤ε，则精确点积 margin 至少为
\[
 \rho-\|(B_{c,y}-B_{c,j})_{1:16}\|_1\epsilon, \tag{10}
\]
实际 kernel 还须扣除对应算术误差；只有对全前缀每个竞争者均保持正值，才能再次使用命题二。
±1 innovation 和首轮实际 bytes→feedback→advance 都会改变特征；没有实际 ε 或覆盖域就不能引用 (10)。
decoder 的 argmax 和 byte 序列化在边界不连续；小参数编辑不自动给小 feedback 改变，更不自动给完整树输出不变。
若要证明 numeric bytes 保持，应分别控制实际 flow/head 误差及每个数值输出离原 codec 量化断点的距离；根 text margin 不提供这些距离。
共享 adapter 或 flow 若被同时再训练，原 Z 必须重建；不能拿本轮旧锚对另一个 θ 签署通过。
这些局部结论不能推出全参数全局最优、自然语言质量、预训练 decoder 或 held-out 改善。
同一浮点参数格点也不能沿连续实数论证声称存在任意趋零的非零 F32 编辑；实际边界应按 words 和明确半径核。

## 7. 可落实的最小有界接口
建议新增版本化 proposal helper，入口为 repair_text_head(soft_candidate, fixed_train_packets, frozen_repair_config)。
它只返回临时修正候选和元数据；不修改旧 checkpoint、bank、actor 入参、原 model.head/advance、UTF8 grammar 或任何接受函数。
配置至少固定锚选择 root/innovation0、全部目标槽、全部合法竞争者、允许编辑 w+b、margin γ、半径作用域 R 和停止上限。
当前新源采用逐槽一次等式最小范数候选：T 目标列为 2γ、其它 256 列为 0，解 ZDᵀ=T−ZBᵀ。
对满行秩 Z，式 (6) 是精确实数解；一般情形的伪逆只有 RHS 在 Z 像内才给插值，否则只是最小二乘。
有限精度 lstsq 及截断奇异值不自行证明原 Z 的秩、盒内可行或不等式 QP 最优；实际返回必须区分这些命题。
它比 (2) 强，可能在 (2) 有解时被拒；这是首版有界算法的能力限制，不得报告所有最小 margin 编辑均不可能。
新源固定 CPU F64 gelsd、rcond=2^−40、每槽只解一次、25 次小系统；未加入新大型 QP 框架、回溯或多轮模型尝试。
γ=2^−8、R=8 是 runtime 提出的新配置候选，本文不把它们记为已执行或已批准；两者必须在源/计划中明确冻结。
R 若采用附加 head 半径，应核全部槽拼接后的编辑平方和≤R²；不能每槽各允许 R，也不能冒称原总步仍为 1/8。
所有槽先在独立临时区形成；F32 盒/合并半径通过后写入独立 trial，再实际核全部合法 margin/目标 bytes；全部通过才返回 trial，原 soft candidate 不被部分修改。
当前源对完整返回的 rank/finite/box/radius/margin 拒绝返回原 soft candidate 并记摘要；lstsq 抛错、非有限 residual 或共享截止异常向外层传播，保已有输出并终止，不声称这些异常均产生完整 fallback 记录。
原 soft candidate 仍只进入一次既有完整树评价；不因为失败增加外层轮数、重算 surrogate 或改变 ungated 语义。
局部求解上限与全局资源截止须分开：全局取消/硬限到达时不得吞掉错误再启动评价，只保原已完成前缀并终止。
若实施真正的不等式最小范数算法，可采用有界迭代，但有限停止只能报告已验证 primal 可行及已得误差界，不得把极限收敛写成当前最优。
例如任意 λ≥0 给盒内 dual 下界
\[
 d(\lambda)=\lambda^\top b+
 \tfrac12\|\operatorname{clip}(A^\top\lambda,l,u)\|^2
 -\lambda^\top A\operatorname{clip}(A^\top\lambda,l,u)\le v_* . \tag{11}
\]
有可行 d 时，½‖d‖²−d(λ) 给原问题目标差上界；各数值项须有实际有向界，浮点 residual 小不能冒充严格 dual gap。

### 7.1 固定计数、容量和输出边界
当前八个 train 目标长度依次为 10,14,13,9,24,21,13,11；含 EOS 共 123 个有效锚槽，最多 25 个槽、7 种不同活跃锚集合。
这组目标恰为 ASCII，但 decoder 仍保全部 Unicode 语言；每首槽有 178 个竞争者，其余当前目标槽有 179 个。
因此全部合法不等式数恰为 8×178+115×179=22009；等式候选每槽至多 8×17 的 Z、8×257 的 RHS。
槽 0..24 的完整 w+b 临时 F64 数组至多 25×257×17×8=873800 B；若复制完整 text head，则是 2236928 B，不能把 solver/native 工作区当作零。
最多每 proposal 25 次小系统求解，16 个 proposal 共≤400 次；次数有界不等于时间一定足够。
新源每 proposal 先取 8 次 initial/actual root head，进入 trial 后再取 8 次 initial 核特征相等并取 8 次 root head；16 proposal 各项新增上限为 256 次 initial、256 次 text head/byte decode。
原 17024 只仍是完整树的 head 调用数，不能在加了上述工作后称新版本全部神经调用仍为 17024；原 soft surrogate 内的 head 调用也须另计。
不增加 encoder forward、eval 选择、四臂四轮、224 完整树、17 个完整 checkpoint（initial+16 proposal） 或原接受次数。
原 600 秒/1 GiB/单 CPU、CPU 480/481、共享子窗 576、96 MiB/485 child+5 parent 及单文件 cap 全部保留。
求解调用前后检查同一绝对截止；已有 parent 仍承担硬停止，单次数值库调用不被软 checkpoint 假称可抢占。
只在既有 proposal.json 32768 B、decision.json 16384 B 及 verification 262144 B 内增设有界字段，不加文件或扩大总 cap。
当前新源逐锚保 root/head 摘要、实际 payload hex/SHA、跨槽最小精确整数 margin、目标相等及有限值标志；未保存全部锚 words、logits words 或每槽最强竞争者。
若不保存全部 logits，外部不能仅靠摘要独立重算每次最大竞争者；应明确这是 worker 全量核后的有界见证，不能叫全原件独立重放。
成功修正前的 θ_s 若只存 hash 而没有完整 words，外部也不能独立重算相对 θ_s 的编辑范数、KKT 或 Gram；最终 checkpoint 不补足这些缺失。
半径/最优性若要求外部独立重算，应另冻结可容纳的原件布局或改用已保存两端定义，不能本轮静默加一个完整 soft checkpoint。
16 个最终 proposal 继续全保存；未装入的内部等式尝试与 scratch 数组不冒称全保存，失败摘要必须明确其缺失范围。
任何新增元数据超过原 cap 即保已完成前缀失败，不删原梯度字段、原错误或原内容门以腾空间。

## 8. 必要验收与手工反例
这些是新源必须满足的静态/运行验收义务，不是本次已运行测试，也不要求额外实验轮数。
第一，8 个锚来自同一个 θ_s / bank / train 顺序；head0 以外全部参数与 static flag 原字相同；临时失败时整个 θ_s 原字不变。
第二，实际目标、前缀状态、123 槽和 22009 竞争者完整遍历；不得只与 EOS 比较、丢掉更高合法非 EOS 类或仅核平均 margin。
第三，真实编辑平方范数、盒、所有有限值和实际 F32 margin 在安装前核；安装后原 checkpoint/完整树原件绑定同一 θ_c。
第四，仍逐轮保存 CE、四项 exact μ 差、结构完成、hold/commit 身份；不能把 root margin success 当接受门或让 ungated 丢诊断。
第五，求解失败不是训练无工作；原 surrogate、线性代数、验证和 I/O 已花费用须保留，unknown 不填零。
手工例 A：一个合法二类槽只有 bias 可变，旧目标=0、竞争者=1/2，要求 γ=1/4；最小编辑为 (3/8,−3/8)，平方范数 9/32。
它在 [−4,4] 内，但任何 R²<9/32 都无解；这展示为何旧小步不会自动跨过离散决策面，不声称当前真实锚有该 gap。
手工例 B：两锚的 z 完全相同，分别要求 a 对 b、b 对 a 严格领先；无论可用参数范数多大，正 margin 约束矛盾。
手工例 C：理想 bias 1+2^−25 对 1 有正优势，正确舍入 F32 后二者都为 1；若目标 ID 更大，原平局规则选竞争者。
因此仅保存实数/F64 residual 不能代替最终 F32/decoder 验收。
手工例 D：只改 static 的 text head，三个 numeric μ 恒定；严格四模态门必 hold。原 soft proposal 之后再修正才保留原三模态进步的可能。
这些例子与真实初始 EOS=0.5 分开；实际模型的 gap、rank、norm、margin、求解耗用和下一轮效果仍待真实观察。

## 9. 接收字段与结论边界
实际 proposal 外层绑定旧/最终 checkpoint；verification/source/layout 绑定 source/codec/bank 与 arm/static，repair 绑定固定 train 顺序、配置及 root/head 摘要，另保 soft text 参数摘要；未保存完整 soft checkpoint 或 anchor words。
另记 algorithm_kind、lstsq driver/rcond、各槽活跃行/rank/residual、γ、R及其作用域、尝试/完成求解数、词级盒/范数/合法 margin 结果。
状态区分未开始、完整返回的局部拒绝并回原 soft、完整有限锚通过、外层异常/资源中断；工作计数只覆盖已完成 proposal，in-flight 异常不由零计数推断无工作，原外层错误与已出版前缀继续保留。
没有实际参数或结果的字段保持 null，不能由旧成功记录或该定理填值；数学不可行、数值失败和接受门 hold 是不同事件。
最终实际树还应记录根 text 是否逐一匹配目标及 (8) 的使用前提，继续完整保存原 584 路径质量摘要和 CE 原件。
margin proof 只说明固定线性 head / 固定锚的输出条件；等式插值只是一种可实现充分候选，不是完整模型或不等式 QP 的已实现全局最优解。
原完整接受门给本固定有限 bank、既定 decoder / fee / μ 下的严格改善；它没有给自然总体、生产共同 profile 或共享参数的全局近优保证。
本次模型/worker 静读确认仍只评价每轮一个最终 candidate，原 CE∧四 μ 交集及 ungated 分支不变；没有执行新候选、预填 margin 成功或声明全域最优。
