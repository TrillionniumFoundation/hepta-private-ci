# M02 Gram/FW 单一 F32 头 R1：独立静态源码复审

## 结论与审阅范围

对冻结 R1 的 worker 全部 929 行、launcher 全部 184 行、冻结清单全部 339 行、构造协议和执行请求完成阅读，未发现要求修改该版本的实质静态阻断。这里的“无阻断”只说明源码与登记方案及验收公式相符，不等于运行成功、收益为正或可部署资格。根代理仍是唯一数值派发者。

本复审没有导入或运行候选，没有读取 H、PCM、OOF 或预测数组数值，没有求秩、求解、训练、模型前向、H/Cloud 调用或新验证样本。初始检查仅含源码读取、字节哈希和 AST 解析。宿主中断后继续使用中断前已保存的完整源码工具原流；恢复后的运行文件仍必须通过原身份门。完整审阅没有要求放宽资源、阈值或重试。

## 固定对象

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| run_common_direction_fw_once.py | 49,629 | 4c26fc831739f6ec7204de7b7e8bebed1c7d470b6113d0a2ef7ec25a1b166fbd |
| launch_common_direction_fw_once.py | 7,787 | 2dfe9c7fbfb65165794a86d93f8004e2a9a312e59489f69788e3687f5c1a0f8e |
| FW_FREEZE.json | 14,260 | 3c137bec334f25d9b00b909481e4acd9a8025f76b2bcec4f810ecebf621c12da |
| EXECUTION_REQUEST_R1.json | 2,224 | 6abecaded15754d9b7d1c38d1b203068c54ed0313b0f27eea75934a1190f70ad |
| CONSTRUCTION_PROTOCOL_R1_ZH.md | 5,710 | b92c33b2ac3b4a474413a1cdb81f72304d1819bcba6bc049dcae52e42bf173b1 |

作者原准备包 Library：libfile_fde3_f-9750324a16208191ade65495f8eb3cd0_8da960a3c0b48191a74898256d846263。本独审不替换或改写该包。源码路径均位于 /tmp/chain446d-m02-common-direction-fw-v1/，本报告附录副本与原身份逐字核对。

## 来源、掩码和旧失败的保留

worker 176–253 行要求旧 gelsd RESULT 为已完成且 A/B 均为负，核对旧冻结身份、六个共享输入的原字节身份、原 rank8 科学源冻结、64 行训练元数据、每行有效长度、有效 PCM 前缀摘要、来源行号及四个各含 16 行的固定来源分区。valid 长度总和固定为 219,723，输入名及 ZIP 成员使用固定允许清单。只允许打开原比较 checkpoint 字节及 HIDDEN.train.npy；不导入 Torch，不反序列化比较 checkpoint，不打开验证、测试或 OOF 数值载荷。

worker 256–321 行仅将有效位置设为 T_ij=t_ij/n_i，掩码外的零表示该坐标没有梯度贡献，不能解释为新增零标签约束。H 限定为 64×64、binary64、有限且处于 [-1,1]；Phi 追加常数 1。PCM int16/32768 的精确字表示与原标签逐行绑定。由原整数重算零头理想质量，要求与旧 RESULT 一致。

原完整模型 checkpoint 身份、用于提取 H 的原参数来源和被选中的零头比较 checkpoint 分开登记。worker 537–590 行明确仅生成 decoder.2.weight / decoder.2.bias 覆盖叶，不声称加载完整 checkpoint。旧 RESULT 的 886,469 B / c853aa806e9781977e64c7f9f680943d0fe8eb54a4f458935989bb1274d33de8 身份被保留，旧 full-fit validation 失败与旧 gelsd 拒绝不被重命名为新成功。

## Gram/FW 构造与两个不同步长

worker 325–472 行实现 K_ij=(Phi_i·Phi_j)(T_i·T_j) 和 G=A K A^T，其中 T 已包含每行有效长度分母。G 只做 (G+G^T)/2 对称化，没有 PSD 投影。所有 Gram 值均作为构造诊断；epsilon、归一化/组装 tau 以及精确最优性资格没有被填成零或 true。

工作 lambda 固定从 16 个 1/16 开始，每步重新计算 G lambda，精确浮点并列时选最小角点索引，循环上限 4096。每步的 r、gamma、gap 和 D 写入日志；D<0 直接拒绝，D=0 且 gap>0 拒绝。非正计算 gap 只导致诊断停止，不被解释为精确最优性证明。eta=clip(gap/D,0,1) 仅用于当前 FW 线段更新，随后以固定左折叠求和归一化非负权重。终态另存对实际二进制浮点权重的精确分数归一化；转换到组装 binary64 的误差仍未知。

只组装一次 C64=(Phi^T * (A^T lambda)) T。worker 475–533 行再对实际已组装 C64 计算 Phi@C，得到诊断 gamma 和 qmax，以 L_diag=[4K/3+1024 beta/729]·(1/2)·qmax 选择一次 alpha=gamma_diag/L_diag。要求诊断 gamma、qmax、L 与 alpha 有限且为正；失败时不另选方向或搜索步长。这个 alpha 是模型参数振幅，与优化 lambda 的 eta 明确分开。

gamma_lower、L_upper、epsilon、tau、xi_q、xi_r 全部保持 null。alpha 是一个固定候选的构造规则，不是已证明的参数路径安全步长。标准 FW 原理并非本项目新发现；数学对象与近似误差边界参见本轮已冻结 Gram/FW 证明及 Jaggi 的原始 ICML 2013 论文。

## 一个 F32 候选与实际标量前向

worker 537–590 行只执行一次 alpha*C64，再生成一个 [4096,64] F32 权重和 [4096] F32 偏置。保存后读回形状、dtype、C 顺序和全部字节；C64 与 scaled C64 是该候选的构造诊断，不是额外候选。量化差只记录诊断，不冒充质量误差界。

worker 593–681 行使用读回 F32 值提升到 Python binary64，在每个有效输出上依次进行 64 次分离乘法与左折叠加法，最后加偏置，再调用固定运行环境的 math.tanh。它没有冒称 Torch、HIA、FMA 或 BLAS 模型前向。输出必须有限并位于 [-1,1]。有效预测字的摘要和实际质量分别记录，掩码外不参与质量。

精确整数重构给出每行 C=mean(t²)、A=mean(tP)、Q=mean(P²)：分母分别为 n·2^30、n·2^1089、n·2^2148。这里的 P 是该次标量前向实际产生的 binary64 输出字，不是未量化方向或理想 tanh 的替代。质量理想端点为 Y0=-1/4-C/2、Y1=-1/4-(C-2A+Q)/2；实际 binary64 求损失端点也单独计算，并逐字核对旧零头基线。理想和实际两端都要求处于 [-4,0]。

## 唯一收益门：量化后实际输出的精确 B

worker 684–744 行以 Fraction 精确计算每个来源 g 的

- d_g=(1/32) sum_i A_i；
- h_g=(1/32) sum_i Y0_i A_i；
- q_g=(1/32) sum_i Q_i；
- gamma_g=min_(theta,mu)[(1+theta·mu)d_g-theta·h_g]。

每个来源 16 行，语音质量为 1/2，因此这里的 1/32 同时包含来源内平均及语音质量，不能再额外乘或漏乘一次 1/2。theta 取 4 beta/9、beta 两端；mu 取由四来源零头均值与不变图像质量 [-4,0] 推出的两个统一端点。全部 4×2×2=16 个角点均被记录，来源概率允许在四个固定经验来源间任意混合。

令 K=1+4 beta，e0_i、e1_i 为实际损失求值与上述理想端点的精确差的绝对值。各来源两端误差预算为 R_g=(K/32) sum_i(e0_i+e1_i)。全体统一门是

**B = min_g gamma_g − (1+8 beta)·max_g q_g/2 − max_g R_g。**

只有精确 B>0 才令 direct_B_positive 和 fixed_development_certificate_positive 为真；每来源界与统一界另有一致性断言。这条曲率界对应输出路径 sP、s∈[0,1]，不是 tanh(alpha C) 的整个参数路径，不能用已保存诊断 alpha 代替此处固定输出端点比较。参数构造的未知 Gram/组装/求值误差不需要填零，因为最终门重新使用实际 F32 头产生的完整有效输出字。

protocol_completed / passed 只表示一次登记流程完整完成，允许 B≤0。源码没有把流程完成等同于收益成功。这里可支持的结论最多是固定 64 个开发样本、四个经验来源、固定标量语义、不变允许图像律下的条件收益界；它不提供 fresh holdout、原模型前向一致性、生产采用或真实费用后的净收益。真实费用界和完整模型转移误差界均仍为 null。

## 资源、一次执行和失败原件

worker 748–803 行按阶段顺序只调用一次构造、一次步长选择、一次量化和一次有效输出验收，核对声明的逻辑操作总量及全部允许 archive 成员。源码、选定 runtime、冻结清单和输入字节在正常终态前回核。计数描述的是声明的点积/坐标操作，不是 BLAS 微指令总数。

launcher 75–180 行只派发一个 worker，已有 execution01 或 launcher01 会拒绝再次启动；stdin 为 DEVNULL，无重试循环。固定单 CPU、数值线程 1，worker 的 RLIMIT_CPU=40 秒、RLIMIT_AS=512 MiB、RLIMIT_FSIZE=16 MiB，body alarm=60 秒；外层监测阈值为 80 秒，单文件/流 16 MiB、产物合计监测阈值 64 MiB。结束状态核 worker PID、冻结身份及实际退出码。

这些不是未说明的硬实时保证：外层以 50 ms 轮询，清理和回执写入可使总墙时超过 80 秒；合计大小是监测与终态检查，并非文件系统瞬时配额。launcher 最后自身回执也有独立文件上限，其字节不属于前一时刻的合计快照。严格硬终止、OOM 或最终清单/回执失败可能使 worker RESULT 缺失；缺失不能成功。已写 STARTED、阶段日志、stdout/stderr 和部分产物保留，不删除失败或自动放宽资源重做。

当前 worker 没有子进程发起代码；launcher 的清理范围是实际拥有的该 worker 进程组。没有因此宣称可清理任意跨组后代或 actor。固定 runtime 文件的字节核对也不等于已证明全部动态装载库和所有传递导入的闭包。

## 恢复后的交接边界

宿主曾清空 /tmp，源码审阅由中断前保存的完整原流连续完成。原始冻结身份不变；作者恢复 FW 目录和 Gram 定理，根代理恢复共享输入与旧失败原件。本独审没有重复下载科学输入，也没有重新触发任何已执行候选。恢复后每个文件是否满足原冻结身份，必须由原 source/input/runtime 门判定，不能从本报告的静态结论推出。

根代理和作者已经收到“未发现实质静态阻断、无候选修改请求”的集中结论。任何后续实际执行回执应独立保存；本报告不预填其结果。

## 引用与附录

1. 本包 source/ 中的完整冻结 worker、launcher、FW_FREEZE.json、执行请求和构造协议；具体函数/行范围已在正文标出。
2. M02_Common_Direction_Gram_And_FW_Certificate_20270102_ZH.md，12,459 B，SHA-256 e1ab03b61f95733513670461fdb5f87d2dca3a560587f181683a6d981738afc6。Library：libfile_fde3_f-2419eca8fbd08191a650dbdf10d452d0_8da960a3c0b48191a74898256d846263。
3. M02_Single_Head_Common_Parameter_Direction_20270102_446d_ZH.md，11,160 B，SHA-256 9abecff7742b87be121ab56355327aabf153ed7e17695d271ab9e354720b03c1。其参数路径曲率与本报告的输出路径 B 分开使用。
4. Martin Jaggi, “Revisiting Frank-Wolfe: Projection-Free Sparse Convex Optimization”, ICML 2013，作者正式论文页：[PMLR v28](https://proceedings.mlr.press/v28/jaggi13.html)。这里只引用标准 FW 背景，不以该论文替代本次固定源码复审。
5. REVIEW.json 保存机器可读结论、源码身份、实际审阅范围及未执行项；SOURCE_COPY_IDENTITIES.json 对附录逐字副本做独立核对。
