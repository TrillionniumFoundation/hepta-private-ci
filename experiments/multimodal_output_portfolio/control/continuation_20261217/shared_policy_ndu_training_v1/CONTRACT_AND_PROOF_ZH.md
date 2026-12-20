# 固定生成器的共享115词策略：准备合同与链式导数

状态为 PREPARED_ONLY。本文及程序准备期间未执行程序、AST、梯度检查、优化器、Torch、模型、codec、远程进程或新科学求解；ROOT 是唯一执行者与 ref 写入者。已有16件原输入的读字节、JSON形状和有理质量核对不属于训练结果。

## 1. 固定对象与来源

程序 `shared_policy_ndu_training.py` 的前8999字节是已独审修复版 adjoint，SHA256 `25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71`；该前缀逐字保留。程序不 import、exec、compile 或运行 ZIP 内的原模型、原树或其他源码。原模型/树只参与字节身份核验。

唯一私有数据文件的逻辑名为 `original_inputs_v2.zip`，670503字节，SHA256 `74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d`。其16个完整成员总2903455字节；`INPUT_CONTRACT.json` 为4380字节、SHA256 `97ca5105f9b2ca1ebaff2df0c59975cc9a1e4bb6f740c5f7c1646413ee415fe6`。全部成员只在内存解包，禁止路径提取和归档代码执行。

固定生成器 checkpoint 为677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，原质量底线 checkpoint 为95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。32个 κ 原分数不变，来自原 mapping 并与16个原审计根对应。原115个 F32 词从完整677d的57088:57548切片，由 ROOT 准备器核全 checkpoint；云任务携带460字节切片与原 layout，不重新授予完整 checkpoint 字节到达声明。

研究模态顺序固定为 `(text,image,audio,video)`，原输出维数 `(16448,3072,16000,12288)`。不借另一个 Rust 接口的模态顺序重排本任务的质量、参数或指标。

## 2. 参数、完整物理 law 和公开信息

仅更新5×22的 W 与5维 b，共115个共享实参数，box 为[-4,4]。每个保存决策节点的特征为 `f=(h16,remaining/2,(2−remaining)/2,mask4)`。上下文编号、video_id、targets、终端质量、P50列号及私有J不进入前向。

令 `l_a=1.5 tanh(W_a f+b_a)`，`p=softmax(l)`，连续参考 law 为 `q_a=1/16+(11/16)p_a`。九个节点全部必须有五个合法动作。由此在实数模型中 q>0 且Σq=1。该连续 law 是显式实验对象；它不等同于原来的16票确定性 Hamilton law。

每根73叶均固定。叶0质量与净报酬对应根 STOP，质量概率是 `q_0,STOP`。对 i>0，令 n=1+floor((i−1)/9)、j=(i−1) mod9、a0=floor((n−1)/2)、a1=STOP 若j=0，否则floor((j−1)/2)。叶概率为 `m_i=q_0,a0 q_n,a1/2`，并在j>0时再乘1/2。两次原创新 chance 各为1/2，未改变物理核。

完整连续 law 在数学上归一，所有73支持为正。程序核实际旧计数、每叶count/1024、原mapping chance×occupancy及各质量行的一致性；新连续值用浮点参考，质量和为1的浮点舍入误差单独记录，不能作 interval 或真实后端保证。

第一 continuation 依据原 controller 的完整 `observations[n]` 字节归组；同一完整公开观察必须有相同原F32状态字、remaining和mask。固定输入实际每根有7组，其中text±是同一组。不得以feature相同代替完整公开观察，也不得提前揭示J。controller的P50列和权重不用于本任务策略前向或基线；这里只取其已保存公开观察。

## 3. 同一递归目标、费用与两层图

每叶 Φ 为原 `reward_q32_raw/2^32`，限定[0,1]。原净报酬已经包含10/64、15/64或19/64费用，内部节点不再扣费。固定生成器及完整树的质量和Φ不依赖本次θ，只有物理 law 与后验归组权重变化。

对每个非根STOP公开组g，用其所有终端叶为 children、原未归一叶质量 `m_i` 为 weights。该组权重为 `M_g=Σ_{i∈g}m_i`。根 children 是直接的根STOP叶和各 continuation 组，根 weights 为 `m_0,M_1,...`。这复用已冻结的公开事件评价约定；没有额外随机源风险层或数据集混合风险层，也不把同步phase当一个新的经济时步。

三种只读评估 profile：mean 为 α=β=c=0；recursive_mean_variance 为 α=1/4、β=c=0；implicit_cubic_q8over9 为 α=1/4、β=1、c=1/8，均 dt=1/8。第三种满足 `(9/8)y+y³/64=m−Var/4`。只训练 mean 与 implicit 两个预声明目标，第三种仅评估。不在看见结果后改profile、λ或选择规则。

每个请求单独完成上述递归，最后取八个请求的算术平均1/8。既有terminal CE不被重命名为这个递归目标；本任务不改既有科学接受门。

## 4. law 导数与共享参数收缩

记 library `evaluate` 已乘根到子节点的value-adjoint后的组内权重导数为 `G_g,i`，根相对于组总权重的导数为 `H_g`。则续行叶 `dU/dm_i=G_g,i+H_g`；根STOP叶只有根weight derivative。原因是 m_i 同时改变组内归一后验与组到根的质量。组内导数不能再乘一次上游adjoint，也不能遗漏根组质量项。

质量约束是普通物理期望 `C_cm=Σ_i m_ci Q_cim−κ_cm`。拉格朗日参考 `L=(1/8)Σ_c[U_c+Σ_m λ_cm C_cm]`。非恒定质量行向叶mass敏感度加 `Σ_m λ_cm Q_cim`；常数质量行直接取精确常数并把其质量参数导数设为0。后者是解析恒等式，不是把F64抵消残差视作精确零。

每个叶只对其实际经过的根/第二决策动作贡献 `s_i m_i/q_node,a`，根STOP贡献s_0。q≥1/16使除数严格正。对每个节点，若gq为上述导数，则 `dl_a=(11/16)p_a(gq_a−Σ_b p_b gq_b)`，再乘 `1.5(1−tanh²)` 和f，累加到同一115词。八根参数梯度除8一次；不把八个独立策略表拼接成共享NN。

当前原adjoint是二进制64数值参考，有根残差和finite检查，未声明全部正确舍入或全域区间证明。这里的链只对固定公开图和连续q成立。硬Hamilton、原codec、Torch后端及改变生成器后的树不被该梯度覆盖。

## 5. v2精确支持门与饱和行

对每个根/模态，用完整73个原质量分数检查 `min_i Q_i≥κ`。若成立，则任何非负归一物理 law 的该质量行都精确满足底线，不要求正1e−10余量。这是充分条件，不是必要条件。若73个Q全相同，则其期望用该精确常数，参数梯度恰为0。

其余行的训练选择仍要求浮点 `EQ−κ≥1e−10`，没有降低κ或宣称这个有限浮点门是未认证真实后端误差界。实际八个text行Q=κ=1，所以强制正数值margin会错误排除全域；v1仅为未执行准备历史，v2在任何训练之前修正该门，optimizer数值不变。新的F32参考整数law另用原Fraction逐32行核符号。

## 6. 固定算法、梯度检查与选择

执行前使用完整实际8根，固定两方向 `(-1)^i` 与 `(i mod11)−5` 的L2归一向量、两步长2^-14与2^-16。每个训练profile使用固定非零 `λ_cm=(1+(c+2m) mod5)/16`；共8个方向/步长比较、16次中心差分值评估、2次解析梯度评估。要求所有绝对差≤5e−8；否则不进入训练。该有限功能门不是对所有参数或Torch的证明。

两个目标各从同一原115词和32个零λ起步，均固定96次Adam参数更新：lr=.05，β1=.9，β2=.999，ε=1e−8，梯度全局L2 cap1，更新后投影到box4。初值及96个更新后点都保存，故每目标97条trace。没有早停补轮、学习率搜索、重试或候选重选。

λ按每请求残差单位更新：`λ_cm←clip(λ_cm−4 C_cm,0,128)`。字段4是 `per_request_residual_step`；由于L平均8根，等价于对整体L的λ梯度使用步长32。参数更新和dual更新都使用同一更新前点的梯度/残差。该量纲由ROOT在执行前明确，不是根据结果调参。

每目标只从自己的97点中按固定v2质量门选目标值最高者，严格大于才替换，平手保留较早点。若无可行点，保存最终点并标明infeasible诊断。有限Adam/primal-dual流程不保证存在可行点、收敛、KKT或全局最优。

## 7. 候选与不同基线语义

报告原保存NN的实际D16完整law；另外报告原θ的连续q初值。二者不能互称基线。每个训练选择点保存F64参数字，舍入115词为F32后重新数学前向，先把该前向的softmax p舍入5个F32词，再用原exact Fraction min-one+11 Hamilton算法；不是把q再送Hamilton。

候选分别报告连续选择点、F32参数的连续参考、F32概率的参考Hamilton计数，以及三个递归profile浮点值。整数评估逐输入×4模态给出精确有理均值、κ、差与符号。整数评估不回头重选迭代；候选没有完整checkpoint，也没有已部署/已采用结论。

数学前向采用Python binary64 tanh/softmax和保存F32特征，不能声称与Torch的linear/tanh/softmax实际字相同。后继真实Torch完整树、来源/资源、32原floor和新接受契约仍是独立工作；本版没有填该结果。

## 8. normal私有入口与资源

TASK固定 `ndu-colab-shared-policy-ndu-training-v1`，与ZIP原合同一致。normal路径使用 `/home/qian-qi/HeptaRuntimeTasks/` 下的 `TASK.py`、`TASK.manifest.json`、`TASK.input.zip`；逻辑私有文件名仍是 `original_inputs_v2.zip`。ROOT唯一绑定、上传和执行，本文不触发请求。

复用已发行Colab私有输入接口，必须有 `HEPTA_PRIVATE_INPUT_ROOT` 和 before attestation。校验单文件inventory、全部size/SHA、task、source SHA、同pid及job/payload/endpoint/kernel/session五项identity；源码不分配账号、云资源、SDK或子进程，不用其他通道补读输入。固定CPython3.13.18，源在准入时显式核实现名和version[:3]；正常resource receipt与实际进程必须一致。

现有科学子进程profile的上限是CPU45/46、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单CPU affinity、nice≥15，明确cgroup=false且不是账号/kernel整体quota。程序只校验实际限制不放宽。自己的工作上限是整个子进程累计CPU32秒，以及从Linux `/proc/self/stat` birth tick起算的45秒wall（tick取整使该计时保守）；另有58秒alarm及正常父60秒child窗。相邻工具/上传/collect费用独立记录，不冒称都被子进程RLIMIT覆盖。

计划恰227次cohort参考评估，上限240：18次梯度门、3次连续初值、194次训练点、12次最终连续评估。额外原基线3个及两候选共6个固定law profile评估不重新生成θ前向。完整成功计划有16488次节点数学前向、1888次递归root评估、192次Adam更新、6144次dual行更新、144次候选Hamilton分配；准入另核72个原Hamilton。没有Torch/生成器/codec、新随机源或新数据调用；本身115词数值优化明确是新的参考训练。

每个隐式local调用最多96次二分，实际7组+根结构给出完整成功上限7296次隐式local、700416次其内部二分。该计算成本在同一个32CPU/45wall工作窗内，超限失败，不延长预算以完成96步。上述是代码的固定调用计数与数学上限，不是实测时间、结果或完成保证。

## 9. 输出与失败边界

科学输出恰 `ADMISSION.json, GRADIENT_CHECK.json, TRACE.json, CANDIDATES.json, RESULT.json`，create-only。每件≤1MiB，总≤3MiB；每次写完flush/fsync并全字回读。标准normal资源/输入attestation、stdout/stderr是父入口另有原件，不混入这5件科学上限。

成功要求最终正常exit0、stdout complete、全部5件身份与normal after-child输入不变attestation闭合。单文件提前complete或RESULT存在均不能代替这些条件。两次完整训练成功后一次保存含全部194点的TRACE；中途资源或出版失败可能只留下准入/梯度检查等prefix，不宣称未保存的迭代已全接收。

资源/出版中断保留prefix并标UNKNOWN，不自动续跑；其他准入/数值失败不训练或立即停止。已写文件不覆盖、不删除。正常collect仍需独立保留全部原件和负结果。结果里的CPU/wall采样位于最终出版之前，stdout保最终采样，不能把前者冒作整个normal请求的总耗时。

ROOT后续唯一上传、PLAN、EXECUTE和COLLECT。本准备仅保存这些正常请求；输入合同、原科学接受门与生产路径不修改，refs不由本agent写入。
