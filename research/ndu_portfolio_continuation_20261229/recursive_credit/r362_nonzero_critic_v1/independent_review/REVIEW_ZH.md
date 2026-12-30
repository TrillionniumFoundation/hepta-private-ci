# R362 已保存实际训练结果：独立算术审计 v1

## 结论与执行范围

SAVED_CRITIC_ARITHMETIC_PASS。本独立校验器实际执行完成 3262 项断言，完整读取并核对 10 个原科学产物、758234 B，覆盖 10 次拟合、402 个 critic optimizer steps、1078 个系数更新、412 条训练轨迹、6 个误差证书和 12 个固定负对照。

核验没有导入或执行 QUALIFY_CRITIC.py，没有新增训练、模型 forward/backward、AD、采样、sqrt 调用、求根、inverse、provider 调用或普通 Git ref。它实际执行的是保存数据上的精确有理恒等式、区间不等式和已有端点的有限多项式见证；不能将此描述成零计算。

本报告支持实际非零 critic 资格在声明有限模型内闭合。物理 theta 更新仍为 0；本轮没有 S23 实际更新、真实多模态模型或连续全初值域的资格。

## 1. 独立验证方法

### 1.1 同一个保存 w 的目标、梯度与优化步

每个拟合先校验完整 frozen 对象及 SHA256，包含名字、target、diagonal、ridge、步长、步数和物理参数冻结声明。全部 412 个保存 w 上，独立计算闭式标量二次目标和 normal-gradient 恒等式，逐项与该行保存值比对；402 个前后记录还满足 w_next = w_prev − eta * gradient_prev，并保持目标不增加。

所有最终 certificate 的 w、normal gradient、目标值、coefficient hash 都与该拟合末行吻合。10 个正定对角 Hessian 的最小特征值和固定步长稳定条件全部成立。

优化误差分别检查：normal L1 / mu 控制到该固定 ridge 问题解的系数距离；真实优化 gap 同时满足目标差、Hessian 二次型和 normal-gradient 表达式。这里的 gap 与 normal residual 没有被用作总体 critic residual 的替代品。

### 1.2 真实冻结下层产生训练标签

C1 的 stage1 标签来自已声明终端边界；stage0 标签逐项来自该次训练实际得到的 stage1 系数，不从理想 stage1 复制。三个训练长度 1、8、64 都核对相同逻辑。

C2 的 root 标签严格等于实际冻结 terminal critic 生成的总体 backup 区间中点。标签及 root 训练未使用 root 真值 oracle。对源文件只进行字节 pin 和 AST 文本检查，确认 population、target、root、local、bound 的构造位于 truth oracle 之前；独立校验器也先由冻结字段构造完整上界，再审查保存 oracle 进行比较。

C3 正确及漏 score 两种教师保持相同的 value 训练；独立资格始终使用真实声明 law 的 score。两种训练的全部 65 个 value 轨迹及对应 value-gradient 相等。

### 1.3 C2 数值区间与 oracle 分离

没有重新求 sqrt 或 inverse。R 区间端点经过代数变换给出 sqrt 区间，再以平方不等式验证；每个 omega 的保存端点也通过逆变换与平方不等式独立验证。

V+1 给出已经保存的 advantage 端点。只在这四个既有端点上使用 192-bit 向外有理区间、40 项正项级数和显式几何尾界，检查 H(A_lo)<=raw_lo、H(A_hi)>=raw_hi，并以 tanh 单调性核验 d。没有寻找新端点、选取迭代 midpoint 或新增 root search。

随后独立核对完整 F_z K 路径项及 G_next + F_theta K 参数项，验证 K、G 保存区间覆盖这些表达式。omega 均严格正，mean 区间覆盖 1。

C2 residual 检查整个保存 backup 区间，且显式满足：
local_residual >= |w − training_midpoint| + backup_interval_half_width。
额外 outward rounding 不超过 2^-128。因此没有把中点 label 当作无限精确的总体 backup。用于训练/证书的冻结 backup 和只用于比较的 true oracle 分别接受上述端点核验。

## 2. 六个证书的结果

下表均为实际保存的精确分数或区间的显示近似。完整精确值在 SAVED_REVIEW_RESULT.json。

| profile | root value 误差上界 | root spatial 误差上界 | root parameter 误差上界 | encoder 总误差上界 | 保存真值比较的 encoder 误差 |
|---|---:|---:|---:|---:|---:|
| C1 steps=1 | 0.534543216 | 0.210765801 | 0.105417252 | 0.526948853 | 0.526948853 |
| C1 steps=8 | 0.075394701 | 0.033227605 | 0.016623313 | 0.083078524 | 0.083078524 |
| C1 steps=64 | 0.072733074 | 0.032079340 | 0.016046814 | 0.080205494 | 0.080205494 |
| C2 | 0.059953728 | 0.032184268 | 0.023469991 | 0.087838527 | 上端 0.054358150 |
| C3 correct score | value 0.044117647 | 不适用 | 0.029411765 | 0.029411765 | 同一精确误差 |
| C3 omitted score | value 0.044117647 | 不适用 | 0.5 | 0.5 | 同一精确误差 |

C1 的空间传播因子 alpha * F_z = 3/2 > 1，核验使用真实的 3/2，不能以 alpha=1/2 替换。两个声明初值均覆盖，encoder J=2 的完整 G+J*K 组合给出上表，总梯度真值 45/64。C1 三组的实际空间/参数误差和相应界恰相等。

C2 的真实 finite-population residual 与 coefficient perturbation 先产生非循环界，然后接 encoder J=2。terminal 三个误差均非零；eomega、ed 也严格正。R361 e0/e1 来自这些已算 terminal 误差，Lv 和 Gstar 以冻结范数加已证误差构造，没有预填未知 root 真梯度。

### 优化已经接近收敛，不等于 critic 已经准确

C1 steps=64 的 root normal L1 约 1.0856e-21，encoder 误差仍约 0.08020549。C2 root normal L1 约 8.9224e-22，encoder 误差界仍约 0.08783853。这与固定 ridge 的偏差及下层误差传播一致。

C3 omitted-score 的 normal L1 约 6.5359e-22，但真实参数 credit 误差仍精确为 1/2。固定负对照还给出 normal residual 恰等于零、真实 credit 误差仍等于 1/34 的代数案例。以上否定“训练到驻点就等于真实 NDU credit”的替代推断。

## 3. 全部固定反例保持有效

1. 参数方向 value-nullspace：当前值误差为 0，完整 credit residual 和实际误差均为 256。
2. 有限节点 value-nullspace：两个节点值误差为 0，空间导数误差为 −1、1。
3. 同一固定光滑 bump 的缩放：L2 梯度量下降而 sup 梯度上升；只声称缩放恒等式，没有伪造采样积分或普遍 embedding。
4. 错误 alpha-only 空间传播严格低估实际误差。
5. 仅保留 G_next 或仅保留 pathwise K 都不能得到完整 9/64。
6. 漏 score 教师 value 拟合完全相同，而总体 EG 为 1/2。
7. post-freeze refit 改变完整冻结 hash，正确拒绝。
8. cost=1/2 时真 STOP、冻结 continue；误差半径未证明同分支，gradient 保持 UNAVAILABLE_BRANCH。
9. 缺一个 encoder 初值时，未覆盖位置 value 误差 1/64、spatial 误差 1，完整均值 encoder 梯度误差为 1。
10. 零优化 normal residual 与非零真实 critic 误差同时成立。
11. 未知 F_z 不填零，全局状态 UNAVAILABLE。
12. STOP-only / M=0 保留三个非零 boundary residual，n_min、t 为空并绕开 concentration。

## 4. 原实际工作和本次核验分开

原 WORK：10 fits、402 optimizer steps、1078 coefficient updates、412 objective calls、412 gradient calls；2 次 inverse / 192 固定步、2 次 sqrt；230500 次有理原语尝试、105978 次 dyadic round，最大操作数 3366 bit、预测中间值 6694 bit。完整字节及字段已核同。

原科学 elapsed_before_receipt 约 3.30138 秒，不能用作完整 provider 建立、传输、收集时间或全部成本。核验器的执行时间另在其实际输出中记录。

本次独立核验新增科学工作计数为零：不增加模型/AD/训练/采样/sqrt/inverse。它检查保存的 402 条训练步间关系，不重新实施这些优化步。

## 5. 资源与回执归属

Root 提供的 NORMAL_COLLECTION.public.json：
3586 B / SHA256 68bd80b2a91fb4c8459c1119b30fe8dcfff3804e1fad86c39e78affa00226b44。

其 normal_state 为 COLLECTED、release_status 为 confirmed、release_phase 为 released，一次 science/runtime/kernel/release submit；科学工作和 10 个产物 pins 均与本地原件匹配。实时 normal collect 及释放观察由 Root 完成，本子任务只核验保存的公开回执，未新增 live provider 观察。私有 control 正文没有读取或纳入包。

## 6. 原件身份与未闭合范围

执行候选保持 immutable blob f029e33b7a149074675ef1518e28648641e5c7f8：
31199 B / SHA256 a1c132d8b9b74906276fc53b10a51f1aa82e34eaebc653148467e3f8094af8a0。

采用理论保持 blob 58a4afddd049d2f19807e06f289e57b2b0403ef7：
16319 B / SHA256 9e3dea70b4e2be2494ef406145244abf71c006b4f94743c7cae2ec2b8dba7ec7。

本轮是冻结特征、声明有限输入/总体和当前参数点的实际训练资格。没有将有限支持替换成连续全域，也没有把固定模型的 affine encoder 自动解释为真实多模态 encoder。下一 blocker 是把当前非零总梯度误差接入经过完整更新线段资格的 S23 物理参数更新；需要独立证明 legality、STOP/action 分支、完整 encoder 链及二阶界。本报告不预先声称该更新已经执行。
