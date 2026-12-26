# PEN 质量失败后的有限条件回退：证明、范围与下一训练缺口

状态：source-only；新 8 例和保存数据消费者均未执行。原科学 H=1、QUALITY=false 永久保留。
本包只复用已实际 fit512 的冻结 ridge 和已经付费生成的输出，不重放 5,888 sessions，不重训 generator，不计算新 exp。

## 1. 已核原件及实际问题

原 FIT/QUALITY：ecc0fceb7bf7c64b37788bc76e6046df90f62bdd，
research/ndu_completion_20261219/pen_pair_task_critic_20261222/numpy_science_actual_v1/。
QUALITY 为 167,052 B / SHA256 3b1d32851200d96c71aff14dd0e0c3916497366e791ac156a7826e3b89ccb2eb。
原 science RESULT 为 373,560 B / 6e5b807c2c8edde61f6d0026ae561cf5255734f0021eaed3c6bdb27b469a2c1d。
已接受只读 reconciliation：09b8d148ba24ffdeb92530a4bbefe520a3a14cf7；
它只闭合旧输出字节和 live-sample receipt 差异，不改变旧 H 的 exit 1 或质量结论。

原菜单为 a0=(8,4)、a1=(6,6)、a2=(4,8)。公共计算前缀为 (4,4)，不是第四个菜单。
每次请求含两份真实 PenDigits 16 坐标输入；不是 USPS。所谓 prefix 是在已知完整输入上暂停计算，
不是未来坐标尚未观察的统计过滤。

256 个已经暴露的 test pairs 的每输出错误数：

|策略|左错误|右错误|联合正确数 0/1/2 的直方图|
|---|---:|---:|---|
|a0=(8,4)|59|232|53 / 185 / 18|
|a1=(6,6)|230|232|210 / 42 / 4|
|a2=(4,8)，原 calibration baseline|230|41|35 / 201 / 20|
|原 learned|144|120|33 / 198 / 25|

learned 选择次数为 [113,2,141]。其 joint moment 改善不能抵销第二输出错误支持
40625/131072 > 0；因此原 QUALITY=false 是有意义的约束拒绝，而非 receipt bug 导致的质量误判。
原 numpy_science 的唯一收尾 bug 与这个真实科学负结果是两个独立事实。

完整原科学核已读：
pen_pair_critic.py 6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad；
pen_pair_verify.py 5150e3dbbdd4f4aac245beb70a10b3a86d83aa98。
ridge 的 mean/scale/系数仅由 fit512 训练，目标是按联合正确数取 1、exp(-5/2)、exp(-5)；
没有单独训练两个输出的错误风险。576 slopes、384 normalization values、3 intercepts 已冻结。
actor v4 index 6da811132ce18df90352f8b4b2d60bc96c406d5f 的一次 alpha=1/8 仅更新三截距，
也优化 joint surrogate；两个输出约束要靠后面的真实 gate，不能从 joint loss 下降推出。
该 actor 在本包不执行、不改动，其旧 H0/science_run_v3 消费路径也不被冒充为当前 H1。

## 2. 常量整策略混合：精确无改善证明

令 w0,w1,w2,w3 >= 0、sum w=1，分别对上表四个完整策略作与输入无关的抽签。
令 d2 是右输出 candidate error minus a2 error。均匀样本分布属于
W_epsilon={(1-epsilon)u+epsilon nu:nu in simplex}，包括 epsilon=1/512。
故任意通过该右输出 hard gate 的混合必须满足

    E_u d2 = (191 w0 + 191 w1 + 79 w3)/256 <= 0.

每个非 baseline 系数都严格为正，因此 w0=w1=w3=0，w2=1。
这是可行集证书，不依赖 exp 外包宽度或目标选哪一个 root moment。
它也适用于只含原三固定动作的子目录。baseline 的两个错误差恒零，但没有严格 objective gain。

特别地，原 learned 与 baseline 的常数 backoff alpha in [0,1] 有
support(alpha d2)=alpha*40625/131072。只有 alpha=0 可行。
不能通过足够小的常数混合把原正违规抹成非正。

还可给 uniform-moment LP 的显式对偶：记每列真实终端 moment 为 M_a in (0,1]。
对右输出 uniform 约束取 lambda=256/79，其余 hard rows 的乘子为零，z=M_2。
则 M_a+lambda*c_a >= M_2 对每个非 baseline 成立，因为 c_a>=79/256，M_a>0，M_2<=1；
baseline 行等号。若仅显式列出 256 个 robust 顶点，给每个右输出顶点乘子 1/79
等价于此 uniform 乘子，因为所有顶点的平均仍为 u。
于是 primal baseline 与 symbolic exact dual 同值；M_2 的认证区间直接由已保存三 atom 得到。
本包不用 LP solver，不重新计算 exponent。

该证书没有排除 w_a(s) 或确定的观察前缀策略：
不同输入上的选择权重不再从 sum_i d_i 中提出，191/191/79 不能充当条件策略系数。
反之，本包 16 个纯规则若全部失败，也只排除这些纯规则；不排除其混合、其它合法观察策略
或重新训练 decoder 后的新完整策略列。禁止把有限目录结论升级成全控制问题无解。

## 3. 本包冻结的 16 个条件 backoff

沿原 fit512 artifact，读取真正共同四点的 192 个 F32 状态字，调用原 sequential F64 critic。
三 score 仅作排序，不是经校准的真实条件 moment 或错误风险上界。
控制器唯一输入为三个原 F64 score words，既不接 label、ID，也不接未来已付费输出。

先用原最低 index tie rule 得到 a*=argmin_a score_a。
若 a*=2 则保持 a2。否则定义 exact dyadic margin score_2-score_a*。
对 a0/a1 分别取阈值 t0,t1 in {0,1/32,1/8,+infinity}：
margin >= t_a* 才接受 a*，否则回退 a2。共 4x4=16，rule_id=4*index(t0)+index(t1)。
rule 0 等于原 greedy；rule 15 恒为原 baseline。
正负零在 exact 值上相等，但源 F64 word 和 critic 全字节身份仍保留。
非 finite word 拒绝，不饱和、不以新浮点减法替代 exact 比较。

该变更保留三种实际完整 continuation 输出和原 shared-prefix 模型状态。
保存目录计算不等于已运行新 native 控制器。未来真实执行仍须验证：
同一前缀 score words、同一 exact threshold/tie、原预算不重置、选中后真实两 paid Emit、
所有额外 critic/controller/加载成本。没有新的 root coin。
每次实际 actor 所需原 critic 6 维工作 [192,192,192,576,576,2] 与 exact margin 工作不能填零。

## 4. 原质量门的精确同 mu 计算

固定数据集 n，epsilon=1/512，
mu^(i)_j = 511/(512n) + 1{i=j}/512。candidate 与 baseline 必须用同一个 mu。

每输出 j 的逐行错误差 d_ij in {-1,0,1}：
    max_mu sum mu_i d_ij = [511 sum_i d_ij + n max_i d_ij]/(512n).
两门均要求 <=0；不改成比较两个 worst 值的差，也不用两个独立 mu。

令 k_i in {0,1,2} 是一对真实输出联合正确数，E_k=exp(-5 k/2)。
本包仅复用原已接受的两个 exp160 外包，E0=1：
(-5,2) 和 (-5,1)，0 新 exp、0 log。
对顶点 r，先合并相同完整 exponent argument 的带符号系数

    c_rk = [511 sum_i(1{k_new_i=k}-1{k_base_i=k})
             + n(1{k_new_r=k}-1{k_base_r=k})]/(512n).

若 c>=0，用 c*lo,c*hi；若 c<0，用 c*hi,c*lo。求和给该同 mu 的差区间 [L_r,U_r]。
