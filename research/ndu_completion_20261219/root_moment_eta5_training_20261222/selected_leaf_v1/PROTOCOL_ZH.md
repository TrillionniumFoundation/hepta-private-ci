# Selected-leaf root moment：五路依赖闭包候选

## 1. 固定范围与未执行状态

只新增 selected_leaf.py 与十二项有限测试；model.py 和独立测试别名 reference_model.py 都是同一已冻结 root_moment_eta5 原件，逐字不改。common.py 只作为原步数、输入和线程合同的已读参考，不调用其旧 runtime() 或训练 main。原 full tree、默认 mean_utility、root_moment_eta5、600步训练和当前实际对照均未改变。

本交付只有不可变 blobs，未在宿主物化、import、AST、模型/AD/测试/训练/H/ref 执行。以下所有测试结果和资源数是源码预期；实际结果为 null。THEORY_ZH.md 是此前已交付的完整265行理论原件，不做摘要替代。

## 2. 五条实际路径

记原 draft 给 p0、文本 logits tl、图像 logits il 与 y0；a0_i 是初态动作分布，pt_ij 是 T 后 token 分布，at_ij 只在 STOP/I 合法，ai_i 只在 STOP/T 合法，pit_ij 是 I 后 T 的 token 分布。完整概率为：

| route / local leaf | p | 最终图像/标签 |
|---|---|---|
| STOP / i | p0_i a0_i[STOP] | y0 / i |
| T / 10i+j | p0_i a0_i[T] pt_ij at_ij[STOP] | y0 / j |
| TI / 10i+j | p0_i a0_i[T] pt_ij at_ij[I] | sigmoid(il + image_refiner(ctx_t(i,j))) / j |
| I / i | p0_i a0_i[I] ai_i[STOP] | sigmoid(il + image_refiner(ctx0_i)) / i |
| IT / 10i+j | p0_i a0_i[I] ai_i[T] pit_ij | 同一 I 图像 / j |

T/TI 的 actor_t 读取该 i 的完整 pt 分布；I/IT 的 actor_i 的 selected/confidence 仍读取原完整 p0，不是 pit。各节点所有 token logits、所有合法 action logits 和原 mask 都计算；没有对抽中的值单独归一化。源直接调用原 context/features/reward/linear 的语义，逐个实现已选择的依赖闭包，不调用 tree()/objective()/draft() 后再选取。draft 的四个线性算子在新接口内只做一次，所有依赖继续反向。

只在实际用到的 T/TI 路径算 text_refiner；仅 TI 算其后 image_refiner；仅 I/IT 算 I 图像；仅 IT 算之后 pit。各 route 的重复样本仍分别计入，不以另一个路径相同标签就擅自复用浮点结果。

## 3. proposal、估计器与两条梯度

固定 D=2^20。每 route 的 counts 必须是 CPU int64、形状 [B,N]、每行总和 D、每个 count 至少 ceil(D/(8N))。全支持下界因此不低于 1/(8N)。该1/8是训练采样覆盖参数，不改变原稳健 epsilon、eta=5 或物理预算。

balanced_counts(B) 给与模型/数据无关的均衡整数 proposal。接口也接收已固定的历史 counts，但本包未实现历史 pilot 优化器，不能冒称已取得最优 proposal。调用期间 counts/words 不得被其他线程修改。

make_words 接受显式独立 CPU torch.Generator 和抽样前已固定的五个样本数；不使用全局 RNG。每个20位均匀 word 通过完整 cumulative counts 唯一定位叶，其真实 q=count/D。数学无偏性条件是调用者提供相应独立均匀 words；给任意固定 words 仍可做有限源码测试，但不能把该确定表本身称为随机无偏性实证。

每 route 至少一个、至多100个样本；B在1..64。返回的 estimated_moment 为五层 importance 均值之和，loss 再按 B 个批次位置平均：
    Mhat_x = sum_a mean_s p_theta(l_as|x) exp[-5(g_theta(l_as,x) - FEE*c_l)] / stopgrad(q_as)
    loss = mean_x Mhat_x

条件于当前参数、输入和已固定 proposal，逐层求期望得到原完整320叶 M；梯度为 exp(-5R)(grad p - 5p grad g)，两通路均保留。原 c_l 是固定叶费用，没有 grad c；但 c 改变指数权重，故仍穿过概率梯度。只 detach proposal，不 detach mass、reward、draft、actor features 或共享图。

估计值字段刻意不叫 full root_moment_eta5：有限浮点 p 可下溢为零，抽样 moment 可为零；它是合法非负估计而不是完整正 moment/CE 证书。不把它交给原完整 moment 的正值准入器，也不取 log。现有训练 fit/main 未改；后继显式适配和资格仍待 Root。

## 4. 按算子计的 forward MAC

draft 四个线性算子分别为 128×32、32×16、16×10、16×64，每输入合计5792。每条选中路径的余费和物理费用如下：

| route | actor0 | 后续线性依赖 | 余费 | 仍进入 R 的物理成本 |
|---|---:|---|---:|---:|
| STOP | 288 | 无 | 288 | 6080 |
| T | 288 | text 3200 + actor_t 288 | 3776 | 9568 |
| TI | 288 | text 3200 + actor_t 288 + image 4928 | 8704 | 14496 |
| I | 288 | image 4928 + actor_i 288 | 5504 | 11296 |
| IT | 288 | image 4928 + actor_i 288 + text 3200 | 8704 | 14496 |

总调用固定25个批量线性算子。每个事件在调用前保存 name、完整输入形状、输出宽度及 attempted MAC；原操作成功返回后才增加 returned。先按 B*(5792+sum_a n_a d_a) 核 forward_mac_limit，再做任何模型线性调用；最大接口边界为173017088线性MAC/调用。五路各一叶为32768B，B=64时2097152；B=2、样本数1/2/3/4/5时210560。

new_work 必须由 caller 保留，成功/失败都不重置；普通输入错误、超预算或运行中错误记 first_error，首个已登记错误不被覆盖。失败注入测试实际进入第15次线性调用后抛出，前14次保留，attempted-returned 差4096；没有把这个差当成已执行/已返回 MAC。

moment 的 exp 元素另记 attempted/returned。softmax/tanh/sigmoid/sort、proposal整型操作、反向、优化器、内存与墙钟不在 linear MAC 内，不能把这份表冒充全部工作。采样 helper 有显式 RNG，但 selected_moment 自身不推进 RNG。无文件、网络、安装或 optimizer。

## 5. 十二项有限测试与独立真值

CASE_PLAN.json 给完整名字和预期。测试只用固定合成数组，shape/数值公式来自已审旧 synthetic_arrays（推广到B=4用于1+3分批），不读取真实数据、checkpoint 或新/旧训练结果。原模型和 reference_model 分别导入同一完整原源码；NoFullTree 子类只禁止 tree/objective，线性、特征和奖励均委派真实模型。FailingLinear 只用于指定失败成本测试。

- 完整320叶期望对照使用集中而全支持的整数 q。对每个叶调用真实依赖闭包，在每层计算 sum_l q_l * importance_l，而不是有限随机试验“看起来接近”；三个原动态训练臂的全部活动参数梯度与完整树比较。
- 概率、奖励、固定费用三个解析例分别用独立标量 exp 公式，不调用被测 helper 生成期望。proposal requires_grad=True 的专例要求其梯度为 None。
- 原默认输出及梯度要求 torch.equal；selected 与 full 的跨形状张量比较为 rtol=2e-10、atol=2e-11，标量为2e-11/2e-12。容差是待执行的有限反例筛查，不是全部参数域的误差证明。
- 11个格式/mode反例、1个预算拒绝及1个中途线性失败都必须返回指定异常，并保留部分计数；错误或晚期计数不符会使程序真实非零。

整套成功预期：12个 test 方法；23次 selected调用=10完整返回+13指定拒绝，另3个 importance单元；8次原完整树/default调用；14次 autograd.grad（其中4是解析标量例）。新 selected attempted/returned MAC 分别13907008/13902912；原 reference 成功前向MAC10342912；新/单元 moment exp2050、原 reference moment exp3200。两个独立 sampler 共返回60个20位 words。它们都尚未实际发生。

正常情况下完整测试预算为至多24249920 attempted线性MAC、14次有限反向和上述固定数组边界。测试源码最后输出全部逐调用 ledger；不利异常不丢弃。标准 unittest stderr 与实际退出/EOF应由 Root 的现有执行包保存。源码没有伪填墙钟/内存/H/完整运行库校验；Root需绑定已用的真实CPU float64 Torch epoch并给有限外层时间/内存帽，旧8项资格不自动准入此接口。

## 6. 最小调用及保留边界

未来显式调用形如：
    counts = balanced_counts(B)           # 或此前冻结、已验证的历史 counts
    words = make_words(leaf_rng, B, (1, 1, 1, 1, 1))
    work = new_work()
    estimate = selected_moment(model, x, target, label, counts, words,
                               work=work, arm=arm, forward_mac_limit=32768*B)
    loss = estimate["loss"]               # 完整返回后才允许 backward/optimizer

本包不执行这段，不选择新训练 seed 或按本轮结果改变预算。原600×64批次、初始化、学习率、评分、物理费用及当前全枚举对照都没有变化。若实际中途失败，不用已返回的部分 route 重新归一化，也不作为一个合格更新。

严格无偏是实数有限和命题；Torch F64 改变batch形状及逆 proposal 权重的舍入可能有差异，源没有假定 libm 正确舍入。前向/梯度有限测试只核所列点；不得推为物理整数 q+ 可微、实际九门通过或免 BP。全枚举参考仍用于初末评分和正式比较。
