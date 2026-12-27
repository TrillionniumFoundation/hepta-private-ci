# 同律数值闭合之后：完整多模态 NDU 的下一步

本轮承接研究分支 `3527681e6f8cca0c7931469fe5a70bc9e2d24836`。主分支增量审阅截至固定头 `beab161a409ec0c621d016065c632a7af905cae3`。源码计划、实际运行、失败历史和完整回读分别保留，不以其中一种替代另一种。

## 1. 研究方向和实现对象

encoder 输出作为多模态生成状态初值，递归 NDU 选择生成、精化、继续及停止，是可以形成明确数学与工程对象的方向。状态需要包含四模态潜变量、观测与缺失掩码、信念、剩余预算和生成历史；控制量需要对应实际可执行的动作与资源分配。

Merton 类比提供动态分配与风险敏感效用的结构，但输出模态没有天然的资产价格、可交易性或自融资约束。实际约束来自时间、计算、内存、调用及质量；将模态称为资产并不自动建立有效收益过程。需要保留同一事件律，固定真实价格映射，把 Stop 和费用贯穿递归，再检验最优策略和共享模型训练。

现有有限状态控制、算子证明和保存点回读已经可以支撑这个推进。它们尚未交付一个完整训练过的全模态 foundation model；全局神经网络参数最优也不由 Bellman 算子的存在或收缩自动推出。

## 2. 本轮已实际完成的数学与数值工作

### 同律 C0 的严格实数参考

`positive_kernel_finite_horizon_v1/b2_strict_c0_v1` 仍使用原两原子事件律，求解

\[
(1+\rho)y+\kappa y^3=m-A\tanh^2 Z.
\]

右侧是风险扣减的负号。当前费用在反函数之后扣除；后续费用留在 child 中进入非线性算子。16 条保存记录分别使用硬终点/精确费用的 canonical 参考，以及原 binary64 child 词精确提升后的参考。两种参考的来源标签保持不同。

唯一实际运行 exit 0、wall 7.018 秒、73 检查通过。35 次 C0 请求中 34 返回，1 次为预先规定的整盒拒绝。反函数根区间最大宽度约 **1.56525201377e−58**；canonical scalar 最大绝对历史点差约 **1.64245151877e−16**，retained-child scalar 约 **1.29432568313e−16**。这些是有限保存点的结果，未成为全域统一机器误差界。

完整 623 成员 ZIP 已独立全读，SHA256 `61ef79d7c24fafe9127382664ba2fb8e4cfcac2e177fc4f09ae792221a8462fd`。精确有理数和端点保存在原件；报告十进制仅作展示。情境层实际 `−np.log(2)` 原词仍缺失，全局点差包含未知总质量偏移，不能置零后声称纯 IEEE 界。

### 多层 raw CE 组合

新组合保留每层 raw log-weight 的有符号总质量偏移。子层偏移先进入父 C0，不能在非线性之后一次相加。固定部署策略与动作菜单分别描述：菜单存在 continue 不等于策略对它给出正概率。

固定六组资格覆盖 raw/normalized 差、Stop 支持、非线性子偏移、2/6/7 情境分片、当前与未来费用，以及失败前成功返回的保留。实际 77 检查通过，17 次 DAG 请求含 12 返回和 5 个预期拒绝。414 成员原归档 SHA256 `6eb7f0481db6d64a62a79681e78b0ace54640fa282c23d552e7b3eab2b9a0a80`；独立审阅另完成 4035 项保存数据检查，没有候选重跑。

非线性资格使用明确标注的合成平方父函数，不能计作物理 cubic C0 的新运行；后者的真实数值证据由上一个包单独提供。

### 不改原价格的递归值域延拓

旧 `[-0.35,1]` profile 统一费用界 `1/60` 未覆盖原实际约 0.01846 的费用，原拒绝保留。新的精确实数区间 `[-2/5,1]` 给出全盒余量 `7/60`、收缩因子 `20/21`，后置费用界为

\[
c\leq b(1-\lambda)=\frac{2}{105},\quad b=\frac25,\quad\lambda=\frac{20}{21}.
\]

固定原价格后 visible count 最大值为 **26357**，原 16459 和 16455 都满足新费用界。唯一有理数资格运行 exit 0、wall 0.0668 秒；归档 SHA256 `65de8a128afcae4515343b910c04caf0f366b861e38e0a9369b4a0ca5fcd108d`。

名义 `−2/5` 与实际 binary64 `−0.4` 的词 `bfd999999999999a` 分开。原 V2 只在 gross Stop/terminal 属于 `[0,1]` 的条件下证明费用下界，未将完整生产域已验证写成 true。显式 profile 正在补齐全部 Stop/terminal、费用、原词和准入接口。

归一化精确实数结果也不能吞掉 raw/机器上下偏移。若分别为 δ_down、δ_up，还需验证 `λb+c+δ_down≤b` 与 continuation 的 `λ+δ_up−c_min≤1`，Stop 上端另验。未知项不能默认为零。

## 3. 端到端收益差距和完整梯度

原 B2 保存结果须用同一 external CE 比较策略：

| 阶段 | 递归 NDU | 动态 external CE | 同 owner 最佳静态 external CE | 动态减静态 CE |
| --- | ---: | ---: | ---: | ---: |
| baseline | 0.7193493047256919 | 0.7840630703483507 | 0.8032715871350706 | −0.019208516786719976 |
| shared | 0.7401673022938778 | 0.8021760374608686 | 0.8164151459538317 | −0.01423910849296306 |

来源为 `four_modal_training_20261227/recovery_actual_v2r2/ROOT_PUBLIC_RESULT_ANALYSIS.json` 和同目录结果分析。shared 静态 mask 9 精化文字、视频，同时输出全部四模态。递归 NDU 与 external CE 是不同目标，跨准则相减不能冒充同指标策略收益差。

原训练仅作一个固定同时更新步长 `1/16`。生成器部分含文本/数值 surrogate 和有限候选；两次 critic 局部 pullback 固定历史 hard payoff，部分 readout/mask/budget bars 未回传。原 native 实际为 16 LINEARIZE、0 VJP，并非 NDU 到模型全部参数的反向传播。

因此下一步重点是目标对齐、状态/信念、动作和 Stop、全局梯度及固定预算消融。C0 的点误差很小并未消除原动态策略落后静态的结果。正在实现的 full pullback 将覆盖同律权重/噪声/child/系数 → C0 → action CE → context CE，再接连续生成器/encoder。离散费用、可见数、动作切换和 hard codec 的梯度范围必须明确。

## 4. 新七视频评测的真实进度

模型与四臂沿用原 development 冻结；七视频为 P17 四个、P37 三个，只有两个 participant cluster。不能记作七个 IID 新用户，不能将历史未知曝光改为从未访问，不能按结果替换失败视频。

ROG 原镜像请求同键恢复成功：normal `1a2b851fa87-49c7-10` exit 0。十份 CPU 环境/锁原件均取回并与原冻结计划逐字和 SHA 核对，原缺的两项按 create-only 原请求补齐。历史某次写入的 UNKNOWN 仍保留；当前十份原件的存在和身份已闭合。

N7 冻结源安装 normal `1a2b8549144-49c7-1d` exit 0：167 文件、123 次 AST compile-only，全文件与 SOURCE_PACKET 相同。174 成员 ZIP 已完整回读，1,466,880 B、SHA256 `79d30addc9504bff74c463e6b6d6c74915db9259f32e8f0067abed0cd7058da6`。科学源清单为 `d7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a`。安装 wall 0.546 秒，没有窗口、模型、目标或科学调用。

接下来绑定实际 model freeze、inventory、producer source、encoder lock 和 window rule，执行 public preparation plan 元数据准入，并在窗口选择前发布身份。随后依次完成 7 窗口/28 observed、CPU28 编码和 N7 G→独立 R→受控 T→S。源码安装和模板不计作这些科学阶段已完成。

资源优先使用 HeptaRuntime Colab/Kaggle。最新 main 原件记录 Colab CPU authenticated/ready/profile_binding_ready=true，Kaggle HTTP_ERROR；ready 不是分配保证，更不证明 T4。实际 compute CLI 的 profile 必须与冻结阶段预算匹配：不能为适配 600 秒 profile 静默缩短 CPU28 原 1200 秒科学上限，也不能继续使用 parser 已拒的 `--state-dir`。

## 5. 主仓增量和执行缺陷

`60366→7719608` 的 142 项变更、139 个唯一 blob、12 归档的 266 成员已审阅。它们在 cell system 研究目录，没有生产 Rust/HIA/多模态源码变化。T8 为 24 构造族×3 臂的72 fits，Python 仍算目标/梯度，1340 候选对应2680次 native Q32标量调用。

guard 与 baseline 的24条接受轨迹相同，CPU/wall较baseline下降约67.13%/64.19%；固定门更便宜，guard相对它的平均质量优势仅约 `7.662e−10`。三臂和负面成本事实保留，不扩成 native 完整forward/VJP或未见任务族结果。

V4/V5为同源单调预算、permit生命周期、精确admitted receipt清理等候选。V5八项回归仍是SOURCE_ONLY；normal task→credit→dataset→参数采用/拒绝→cold next-use尚未构成生产闭环。

`7719608→beab161` 的两提交16正文、24封装payload和584元数据检查全部完成。保留Colab CPU readiness、原plan解析exit2和help exit0原件。修正CLI请求保持逻辑request/account/science/limits，但尚无T8成功plan/allocation/run/collect/release。新增V5发布回执不是新Rust执行。

另外修复了一个具体CI原件丢失缺陷：旧driver在首份malformed XML触发ParseError后，未继续保存后续JUnit。V2先持久保存三个固定slot全部原件再解析；失败保留、继续收集，旧passed先改pending，copy/parse失败不能通过。原运行入口及331测试语义不变。

最终实际验证14项新回归和8项原兼容测试均exit0；完整257成员归档包含旧复现和早期修订失败。这闭合候选driver缺陷，尚未替换生产CI，也未宣称旧331项已全通过。上一发布commit的Actions观察仍含queued/pending。

## 6. HIA 和剩余出口

HIA可以承担有明确ABI、资源及数值语义的kernel、记录、受控执行和后续VJP；控制研究不必等整套语言迁移才推进。当前native边界主要为加权矩与Cholesky/Z；tanh、cubic inverse、费用、CE、完整状态及训练在host。旧语言清单不能证明已有生产F64 exp/log/tensor/反向图，最新manifest失败也保留。

| 对象 | 本轮状态 | 剩余出口 |
| --- | --- | --- |
| 保存B2同律C0 | 实际34返回、1预期拒绝、73检查 | 全域机器界与缺失context原词 |
| raw CE多层组合 | 六组实际通过、独审完成 | 接入物理递归树和控制器 |
| 原价格递归可行域 | 新精确费用界成立 | Stop/terminal profile和raw/IEEE预算 |
| 全局NDU梯度 | 旧缺口定位，新接口推进 | 完整VJP、方向导数及实际接线 |
| 新七视频评测 | 十原件镜像和167源安装完成 | 计划发布→窗口→CPU28→G/R/T/S |
| 同目标策略收益 | 动态CE仍落后静态 | 新方法与固定预算消融 |
| HIA端到端 | 局部native边界明确 | 完整数值/梯度能力与真实成本 |
| 主仓闭环 | 两批增量完整审阅 | ordinary-learning生产接入和标准CI |

所有出口继续以实际推导、运行和完整原件为准。没有创建周期续研任务，没有用长时间等待充当研究，也没有把未完成部分标为全部闭合。
