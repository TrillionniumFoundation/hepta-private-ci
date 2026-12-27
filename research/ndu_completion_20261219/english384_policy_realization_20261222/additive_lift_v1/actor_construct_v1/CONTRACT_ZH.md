# joint96：固定加性势到原共享权重的单次构造

## 1. 本次交付与准入边界

本包是待 Root 审阅的可执行源码。所有 actual 槽均为空；作者没有运行本次训练、Gram 求解、Python 编译、导出、Reader、模型或 H。本次新计算明确包含一次动作势训练和三次 Gram 参数构造，不写成“0 fit”。原 200 步 critic、task/P 拟合、encoder、teacher、DP、flow、actor rollout、CAL/TEST 的新增调用均为 0。

输入只用 Root 已接受 joint96 原次的 240 个公开键，原顺序及 target 不变。原物理 science.frames/SCIENCE_INDEX/SCIENCE_SUMMARY 首末全文 SHA 和九字段 metadata 接合；25 个原逻辑成员全部索引，但只解开固定五件：图、共享策略、左右原任务 HEAD（取六项 encoder identity）与原 MF。未解开的20件没有被新计算。geometry 原文124832B保持原 pin；它报告48个左向量、48个右向量、5组 control+mask 与40矩形无 XOR，只排除该障碍，不证明新拟合可行。

原闭包包含3368节点。本次仅读取这些节点；不重建图、不求值 teacher、不调用 flow。全部 public key=[800 Q24 words,legal4] 与图及 geometry 相接。训练字典编号、gid、episode ID、control group ID 只用于查原数据和审计，最终模型只含四列各800实权重和偏置，再由原 exporter 产8个384维 HEAD。

## 2. 离散动作势

令三个表分别为 A_L∈Z^(48×4)、A_R∈Z^(48×4)、A_C∈Z^(5×4)，全零起点。对原第 i 行，分数 s_ia 为三表对应项之和。每次只从原合法菜单中排除 target y 后，取分数最大的竞争者 b，同分按最小槽编号。

若 s_iy−s_ib<1，三表的 target 项各加1，竞争项各减1；其余不变。原行顺序不洗牌。上限4096 pass、100000 update。只有完整一轮0更新、且最后固定240行只读 margin 核对均≥1，才允许进入 Gram；达到任一帽仍未满足该停止条件就保留失败/unknown。不依赖感知机必收敛的未经核可分性假设。

最多983040训练 row visits，另240只读 validation；至多7866240次三项分数求和的二元加法、600000个整数参数增减。每个表项绝对值≤100000。UPDATE_INTENTS.jsonl 每条≤160B、至多100000条；写 intent 后才更新，256条一组 fsync，正常关闭再 fsync。结果中的更新计数才表示已提交更新；崩溃时未同步或尚未应用尾部不得假定已完成。

## 3. 三个原公开矩阵与 F64 求解

左、右 X 分别48×384，元素为原Q24/2^24。control C 为5×33，前32列是对应公开control/Q24，最后列恒1。mask仅选择合法菜单和训练分组，不作为额外模型坐标。

每个矩阵 X 解 GΛ=T，G=XXᵀ，四个 RHS 对应四动作；数学目标为 W=XᵀG^(-1)T。若满行秩且实数运算精确，这就是满足插值的最小 Frobenius 范数权重。实际代码是固定 F64 部分主元 LU：主元绝对值最大，同分取最小行；阈值2^-40·max(1,max|G_ij|)。数值 rank/conditioning 拒绝即停，不加 ridge、不删行、不换特征，也不将拒绝当成数学奇异性的证明。

完整精确整数 Gram 分子、共同分母Q24²、实际F64 Gram/部分LU/主元/排列/dual/权重均保留。实际F64权重作为精确 dyadic 再与原矩阵做整数点积，所有404个输出逐项验证插值残差≤1/64。三项合成的每行动误差≤3/64，因此原整数目标margin≥1时，F64仿射 target 对竞争者的间隔≥1−6/64=29/32。这是实际存储F64上的后验门，不把 LU 计算本身称精确，不借任意迭代收敛率。

固定上界：
- 三 Gram 上三角构造：903663个整数乘项；
- LU factor updates71470，factor divisions2266；
- 四RHS三系统 triangular乘项18128，solve divisions404；
- 权重乘项148116，精确 dyadic 残差乘项148116。
这些是本次新参数构造工作，不能计入0模型算术。

## 4. 一次公共正缩放与 clip 几何

在 k=0,…,63 中按序选择第一个合格的公共正尺度2^-k。每个实际 math.ldexp 结果都逐系数验证 dyadic 比值恰等于原值/2^k；任何 underflow 改变值都不接受。本规则不是 Reader 结果驱动调参；原 Reader 只对第一个几何合格模型运行一次。

每动作需精确满足两侧 L2≤1/8、32 control 的 L1≤1/2、|bias|≤1/8，并通过原 quantized_critic 的整数参数约束。尺度公共且严格为正，故理想仿射排序不变。

设原800维 Q24 输入为 x，Q=2^24。相对于实际缩放后未裁剪仿射分数，每行动的全部系数量化和三次原 RNE 的 tick 误差界为

E_i=Σ_j|x_ij|/(2Q)+2。

其中 bias 量化0.5 tick与三次RNE合计1.5 tick，共2；侧 HEAD 在原整数 L1≤3Q 时不会触±8Q的中间clip。若未缩放仿射 tick 分子为 N_ia、分母 D_a，则本次要求

2Q|N_ia| ≤ (Q²/8−Σ|x_ij|−4Q)·D_a·2^k。

因此理想绝对tick加E不超过Q/16，实际最终clip不激活。代码还以实际 Reader 得到的 Q32 值再核 clip count0及逐行动 dyadic 误差界。若出现理论门已过而此门失败，是实现/输入/来源矛盾，必须保留并拒绝。

缩放可能使真实整数排序无法区分。即使前面门全过，也不预告原生行为匹配。未找到scale或最后Reader不匹配都记 unknown/failed_candidate；不继续另一个scale或新候选。

## 5. 原8 typed HEAD与全部240行原读出

原 english_pair_math.py、english_pair_fit.py、english384_head_export.py、english_pair_reference.py、common_clock_reference.py、task_cpu600_frames.py、task_cpu600_runtime.py 七件原字复用。reference 的导出/Reader函数对象也核为相同原绑定。旧 fit_matrix/critic_fit/task_fit/rollout 均不调用。

8组为4动作 emit/left/right/abstain ×2侧 left/right，每组保存原 MASTER、HEAD、EXPORT 三原字文件。role为原 critic-* 合法角色，side bias为+0；8HEAD使用原 encoder 六digest。provenance 六项指向本次 INPUTS、SOURCE_FREEZE、CONSTRUCTION_RESULT、OBJECTIVE、NORMALIZATION、实际 RUNTIME_BEFORE；不借旧200步训练的结果或旧numeric epoch归属新参数。

读出必须先解析8个刚导出的 HEAD.value_q24 回装模型，再逐原240行调用：
- critic_projections：每行8个原 head，合计1920返回、2949120 projection乘项；
- critic_scores：合计30720 control乘项、960 control返回；
- 原 selected_action：240次，unique legal max，否则slot3。

selector的完整state校验从保留图中取得，使用同world现成P表仅满足原state validator；未来P条目不进 logits、feature 或比较，也不调用P估计器。实际mask必须等于保留菜单。禁止新增pasting假设、按audit gid拆同公开键。全部图choice occurrence与共享表一致才可准入。

保留每行全部projection、4个Q32分数、ties、selected/target、精确margin、量化误差与clip；普通target mismatch不提前截断剩余Reader行。内部输入/算术门失败则保留实际完成前缀。8HEAD不是8个新模型训练，Reader是已接受Python整数参考，不冒作Rust/Cell live调用。

这些分数是 ranking logits，不是已校准Q/NDU。全部240槽匹配只支持固定缓存图下同 operational transitions、路径、费用和assessment；不继承raw score trace，不自动采用、不新算NDU/风险，更不推出population性能。

## 6. 实际入口、预算与保全

准备与科学请求各有独立固定key；本包没有派发。Root材料化成功H0/full/durable双EOF，receipt19源双读一致、14Py compile-only、run_v1不存在之后，才可考虑科学入口。

固定新root /home/qian-qi/.cache/ndu-actor-additive-joint96-282018-v1；
旧 joint96 run只读，绝不覆盖。准备只建source_v1及PREPARATION_RESULT，H120s、内部100/110s、512MiB、CPU100%、nice15、stdin≤1MiB。科学H600s、内部500/580s共享、1GiB、CPU100%、nice15。所有工作（训练、Gram、读取、runtime观察和留存）共用预算，不因进入下一phase重置时钟。H杀进程时只保证已实际持久化文件，不能把无返回内部参数冒作完成。

每文件≤16MiB，总写≤64MiB，完整读请求≤512MiB；原runtime模块自身≤256files、单件≤32MiB、单次≤128MiB，不套旧机器observations。启动预载warnings并导入全部被用模块后才做snapshot，末次完整比较当前解释器/标准库/实际映射DSO和所有源文件；numpy/torch/ONNX等不准入。启动检查96MiB逻辑free headroom并不预留空间，也不证明memory/time充足。新source每件前后完整内容与metadata，全原3物理输入同样首末全读。

最终manifest不含自身，每个实际完成文件都具bytes/SHA；若失败只列完整前缀，未返回/半写文件不能冒作已完成。保存阶段状态、完整势表及update journal、Gram/残差、缩放记录、参数、24导出原件、240读出、源/输入/runtime首末观察、RESULT和MF。最终是否技术完成仍需原H退出0、complete/durable、双EOF及Root全件接受，数学门或内部complete不能代替。

## 7. 固定输出与失败含义

正常成功应有40个文件（含MF）：
1 RUNTIME_BEFORE；1 INPUT_ADMISSION；1 UPDATE_INTENTS；1 POTENTIAL_RESULT；
3 GRAM；1 SCALING_RESULT；1 CONSTRUCTION_RESULT；
24 MASTER/HEAD/EXPORT；1 CRITIC_Q24；1 READOUT_240；
1 SOURCE_OBSERVATIONS；1 RUNTIME_OBSERVATIONS；1 SCIENCE_STATE；1 RESULT；1 MF。

文件计数须以实际manifest及H收尾为准。若初始目标全部已有margin会没有journal，但从全零且有合法竞争者的本固定训练必至少一次更新；输入/预算失败仍可能0文件或任意合法前缀。本包不增加 synthetic qualification，不执行任何新测试。本次源码静态校验与原字来源核不等于执行通过。
