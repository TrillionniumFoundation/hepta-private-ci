# 固定 0b3bc11 主树新增 progress-tail / continuation 校准独立审阅

## 结论与范围

本批确认了一项可复用的真实实现：独立的、受限的确定性 progress-tail NDU 原生核，以及它的原始资格和随后与 stochastic 核组合的正常 Rust 门。原始 63 次调用中，39 个有效图成功、24 个坏输入拒绝。我们没有重放这些调用；本批仅读取冻结源码与原始保存字节，运行了两个独立的有界 JSON/TSV/整数身份审计。

新 calibration 目录提供完整的有限样本 continuation 矩误差与策略 regret 推导，包括失败选择补充；它仍是 SOURCE_ONLY 理论。没有真实条件 law 样本、估计器运行或已校准媒体效用被该目录提供。progress-tail 的每条转移是单原子，条件方差恒为零，因此这次原始资格没有验证非退化条件风险、联合媒体分布或学习中的 NDU credit。

固定基线为 28cb55193e2fb9373c293635dd464d9910f3790b，新增范围固定为 0b3bc11bfca8ee32417a7e07a99586440f526db2。此前 28cb 的 canonical 全树分类和 BATCH01–06 全文范围保持原样。Root 告知新 main 比旧 ref 多 64 个提交；本批没有把返回 300 条的 compare 当完整差异。我们直接取得了目标子树的未截断 Git 树。

| 范围 | 完整身份库存 | 本批语义/保存数据范围 |
|---|---:|---|
| hepta-bellman-operator 根与 src/examples | 旧 53 路径、新 58 路径 | 5 新文件 + lib 7 行导出；这 6 件全文，另外 3 个不变数值依赖全文 |
| continuation_moment_calibration_v1 | 9 新路径 | 9 件全文理论、协议、修订与发布记录 |
| rust_moment_ndu | 旧 778 路径、新 1362 路径 | 584 件全部新增于 progress_tail_ndu_v1；无旧路径修改/删除 |
| progress_tail_ndu_v1 | 584 路径、461 唯一 Git blob | 保留 292 路径全文；另外 292 只有完整库存，未作全文覆盖 |
| 原 science 产物 | 索引 413 件 | 本批完整核 255 件；其余 158 件未取正文 |
| 当前目标原件合计 | 311 件、2,331,958 字节 | 16 个源码全文；9 个理论/文档全文；1 个已读父 blob 精确复用；3 个协议全文；15 个报告/日志全文；12 个身份表结构接合；255 件原数据审计 |

另保留旧 lib.rs 的全文，并验证：完整新 lib 删除唯一的 7 条新增声明后，整字等于旧 Git blob。该项是完整逆向 diff 继承，不冒充一次新的独立全文阅读。详细逐路径状态见 SEMANTIC_READ_LEDGER.json；哈希、目录库存和结构审计都不被计成未读源码的语义审阅。

## 一、精确源码与调用边界

以下均为固定 0b3 的 Git 原件：

| 路径（crate 内） | Git blob | 字节 |
|---|---|---:|
| examples/progress_tail_ndu_probe.rs | da7783dff8b8f842c9bf019081d5fb23e1921950 | 4,015 |
| src/lib.rs | 160ef58aecd6867b70ec7ae9c2b547c9b9cfe728 | 15,194 |
| src/progress_tail_input.rs | d7bf780bca36ac4d06c179d4b67547bd2e270942 | 8,774 |
| src/progress_tail_ndu.rs | 97ce1be2e4c5d5fde5a0134e2745018ba99cf345 | 8,948 |
| src/progress_tail_ndu_tests.rs | 620834754086dea4c1108bcb7c383174a6a571c5 | 7,782 |
| src/progress_tail_numeric.rs | 779c4639da0c5779e920a263327584ba1638f3df | 11,467 |

不变依赖全文包括 moment_ndu.rs（c51ff48…）、moment_ndu_range_v2.rs（da63442…）、work_control.rs（e5d070e…）。各完整 SHA256、原文和 Git 身份均在包内。

调用链是 probe 读取受限 ASCII → parse 已声明图与 profile → 同一个 WorkControl/计数器下倒序 DP → 输出全部状态、服务、宏、完整选中策略和数值计数。lib 只新增模块和六个导出。实现没有 encoder/decoder forward、自然质量 evaluator、学习器更新、artifact 发布或线上采用入口；返回权限明确为 DENY_ALL。

这次当前 crate 合并保留所有原 stochastic 导出。科学资格使用的旧 lib 为 14,912 B / SHA256 40e0d0edb995f6c35d3f6d3b52dca7660f1c3d4adf6660ed5d2abe291083da7e；它不是当前 15,194 B 的合并 lib。五个新实现/测试/probe 文件与科学 V2 freeze 原字一致，三个数值依赖也一致。当前合并 lib 与另一个 172 件 integration freeze 一致。这两条证据链分别保留，没有把旧 ELF 称为当前合并 lib 的重新编译物。

## 二、数值、时钟和费用检查

契约固定 delta=1，0≤lambda<rho，负值域 [-M,0]，M≤4。令

H(v)=(1+rho)v+lambda log(cosh(v)),  g=H^{-1}。

普通服务是 g(V(next)−service_fee)。剩余 n 槽的固定 WAIT 宏为 S0=terminal，S(k+1)=g(Sk−wait_fee)，总共恰 n 次。宏在父状态作为一个完整候选值；没有再无条件多套一次 g。

线性分支精确实数关系是 q^n terminal−fee×sum(q^j,j=1..n)，q=1/(1+rho)。源码 geometric 的偶数公式 S(2m)=S(m)(1+q^m)，奇数再加 q^(2m+1)，幂次与手续费次数一致。非线性粗包围利用负域上的

x/(1+rho−lambda) ≤ g(x) ≤ x/(1+rho)。

未被服务严格包围上界淘汰的宏再逐槽精化；粗、细区间相交。终端损失只放入 S0 一次，WAIT 每槽一次，普通服务费只进入该边 RHS 一次。选中普通服务时另用下游完整 policy interval 传播，不把下游 optimal interval 当成已选策略实际值。root gap 用最优上端减完整策略下端后向上舍入，并受共同域 M 限制。

V2 profile 对 beta×M≤1 做精确 dyadic 乘积判断。其 contraction 采用 kappa 的下界、分母下界和 reciprocal.next_up，确实给出 1/[1+delta(rho−lambda)] 的保守上界。这里没有误用旧 V1 的普通 RN contraction。当非线性中心点来自旧 moment point solver 时，新代码重新用向外 log-cosh 级数包围残差，再加输入区间半径。旧点解的 numerical_error_bound=None 没有被直接变成证书。

log-cosh 的 cosh 正级数与 atanh 对数级数保留上界尾项；达到循环上限不隐式将尾项置零。最终区间推导依赖 Rust binary64 RN/next_up/next_down 的规定语义及被接受 profile 的共同不变域。本批没有执行新的曲线计算或根求解来替代理论检查。

所有解析、端点、点解、策略传播沿同一个工作计数器；计数器先加一后 checkpoint，所以拒绝的最后一 tick 可能计入字段。这不是“已完成机器指令数”。有界扫描、摘要、分配、格式化和 I/O 不在 tick 里；probe 的内部时钟在 stdin 读取后创建，外层原记录另有整组/单次限制。当前契约已明确该区别。费用中的一 tick 价格是声明 tariff，不是经过识别的 CPU、电力或全模型实付价格。

四模态 compiler 的 holding drop 为 ceil(exact-rho×phase_price)+256 ticks。这给确定性 WAIT/service 交换提供严格余量；还必须保持两顺序的资源、owner quota、信息和报价条件。Rust 输入核本身不证明这些 caller 语义。该 compiler 固定四个独立请求，最大进度 (32,2,2,8)，全完成需 44 个阶段而期限只有 36；它没有把全完成伪装成可行解。清理协调器占一次 owner 操作但声明效用费为零，其余模型停止和 close 各一次费用，这个不对称在 objective 中明确保留。

## 三、本批独立保存数据审计

SAVED_STRUCTURE_AUDIT.js 只读取已有 UTF-8 JSON/TSV、原 binary64 端点和整数；没有 import/执行仓库科学代码。以精确 2^-1074 整数表示比较 binary64 区间和 root gap，按原整数费用与 dyadic bound 核准入，并从原节点/动作/TAIL 结构独立重算计数。LINEAGE_AUDIT.js 核对预冻结输入、source before/after、integration gate、calibration 发布成员和已保存费用分数的代数身份。

| 项目 | 本批实际审计 |
|---|---:|
| 原始 input/stdout/stderr/RECEIPT | 252 件，63 次原调用 |
| 加 seal、QUALIFICATION、EXECUTIONS journal | 共 255 件，1,603,766 B |
| 有效 / 拒绝 | 39 / 24 |
| 状态 / ordinary service / TAIL | 3,028 / 8,109 / 2,911 |
| 检查的显示区间 | 17,154 |
| 有效调用原 work 总计 | 4,102,727 |
| 原结构检查 | 368,784 项，通过 |
| 来源、metadata、分数接合检查 | 1,197 项，通过 |
| 本批新增 native / 模型 / 根 / 参考 / 测试 / H | 全部 0 |

17,154 比原独立参考的 17,076 多 78，是 39 份输出中各重复显示的 root optimal/policy 两个区间，不是多执行了 78 次计算。source 与原数据审计前后身份一致。255 件全部与 seal、逐次 receipt 和 413 件原索引接合；全部 63 个输入还与原 STRUCTURAL_PREFLIGHT 的预声明 SHA 接合。

39 次原成功调用均完整输出、原 exit 0、原 gate=1；24 次原拒绝均非零退出、无超时、stdout 为空，保留 attempted tick 与完整错误流。全部输入、三个输出流、receipt 和执行 journal 都保留。我们没有重算那 49,539 个已保存 Decimal/Fraction 参考根，没有读取其全部正文，也没有把作者原 360,475 项审计算成本批执行。

原科学 H 为 1a2c3186cff-49c7-18f40，保存 status 为 succeeded/exit 0，output_complete/output_durable 为 true。原科学墙钟 29.22250118199736 s；原外层阶段 29.34136526400107 s。观察的原 cgroup 为 memory.max 536,870,912 B、cpu.max 100000/100000；这与逐进程 RLIMIT_AS 是两个独立字段。

### 主要图的原实际计数

| 图 | 总状态 | semantic/padding | 服务+TAIL 边 | 原 work | 原 root gap |
|---|---:|---|---:|---:|---:|
| holding 1,000,000 | 40 | 7 / 33 | 47 | 106,525 | 3.4527936065842375e-14 |
| holding 1,300,000 | 45 | 41 / 4 | 88 | 26,951 | 2.3203661214665775e-14 |
| holding 1,610,000 | 107 | 105 / 2 | 278 | 62,414 | 1.5265566588595906e-14 |
| 四模态容量图 | 2,478 | 2,478 / 0 | 10,259 | 2,313,211 | 1.9539925233402758e-14 |

四模态图的 10,259 边为 7,844 个普通服务 + 2,415 个 TAIL。原输出 center_point_calls=10,590，tail_scalar_steps=372；所有六类 NUMERIC 字段与原结构独立接合。padding 也付真实 native 搜索 work，不能在费用中删除。

### 当前合并版本的历史正常 Rust 门

我们取得完整 just-test.stderr 原文并逐条核对 117 个不同 PASS 名称、最终 117/117、0 skipped；另读完整 just-fix.stderr。它们属于原 integration H 1a2c3390b1e-49c7-19391，不是本批执行。两次原门 source_before/source_after 均为 172 件且与 integration freeze 一致；test 后 fix 未改这些源。原记录明确 tests_repeated_after_fix=false、科学资格重放次数 0。当前新 lib 和五个新增文件都与该 integration freeze 的 Git/blob/bytes/SHA 接合。

## 四、完整费用和原负结果

declared_cost_review/audit_cost_bounds.py 全文已读；本批没有运行它。对其保存分数，我们独立检查正分母、十进制上下舍入、差值乘原逆导数界的整数恒等式、三档符号，以及 work 与原 TSV 的一致性。没有重新读取旧八个 baseline 的全部原始 body，因此不把原 76 项完整 baseline 审计冒称本批重做。

| MAC 档 | 已保存完整 setup 后相对最好旧 baseline 的包围 | 原结论 |
|---|---|---|
| 1,000,000 | [-0.000010495073939, -0.000010443627403] | 严格负 |
| 1,300,000 | [-0.000002655270967, -0.000002642254871] | 严格负 |
| 1,610,000 | [0.000013413503878, 0.000013479580294] | 严格正 |

共同 setup c0 仅在两个 RHS 的差中消去；完整效用仍分别是 g(J−c0−work/S) 与 g(Jbaseline−c0)。使用负域 g'∈[1/(1+rho),1/(1+rho−lambda)] 传播差值，代码没有把共同非线性逆映射删掉。

这给出声明目标和收费下的可复用算法进展。旧 holding 原算法三档全费用负结果保持不变。当前第三档正结果没有新增媒体输出/质量观测，没有证明当前算法在全部求解器中 setup 最优，也没有把单次 wall 比值变成重复 CPU 加速基准。

## 五、continuation moment calibration 数学核对

完整 9 件原件包括 THEORY_SOURCE_ONLY_V1_ZH.md、FAILURE_SELECTION_ADDENDUM_V1_ZH.md、两份独立审阅和发布记录。核心理论要求有限 H、共同公开状态/动作与完整联合后继、冻结的 encoder/状态划分/终端/fee/profile、所有值在共同 [-M,0]，并在任何数据前固定各 stage-state-action 行的 n_j。

它没有要求逐个核坐标的 TV 被小样本精确估计，而是针对每行实际需要的两种 continuation 函数——经验最优续值与实际所选完整策略的经验续值——分别控制中心一阶矩和二阶矩。必须保证这些续函数对当前 stage 行样本而言由未来 stage 数据决定。于是条件 Hoeffding 可逐行作用；两函数 × 两矩 × 两侧给 8 的 union 因子。

对真实全支持区间宽 w，中心一阶矩误差 ≤w a，中心二阶矩误差 ≤w²a/4，variance 差 ≤5w²a/4，其中 a=min(1,sqrt(log(8J/alpha)/(2n)))。因
d[beta delta(sqrt(1+v/delta)−1)]/dv ≤ beta/2，
局部风险误差系数为 w+5 beta w²/8；delta 在此上界中消去是正确的。interval 必须是预先有效的全支持界，不可用样本 min/max 冒充。

同一 profile 给 C=[1+delta(rho−lambda)]^-1；E_t=C(E_{t+1}+epsilon_t) 递推。经验最优和实际选中完整策略各有一份 E_t，故真实 regret ≤min(M,gamma+2E0)。gamma 必须是已选完整策略在经验模型下的全策略差，不能换成单节点 greedy 误差。上述数学成立的条件没有从普通训练日志自动产生。

失败选择补充是必要组成部分：先对所有数据定义总的、stagewise 的策略规则，再用 global G 只控制是否发布证书。若先看当前层结果再改写以后层 fallback，会破坏未来可测性。可得 P(G∩坏证书)≤alpha；不能自动说 P(坏证书|G)≤alpha。条件式最多由 alpha/P(G) 再截 1 控制。该补充与原正文共同阅读后，未发现这里的确定定理阻断。

固定目录没有真实 sample-law、数据采集/概率校准实现或实际 confidence 证据。若将它接到自然媒体，还需独立证明公共信息条件、同根同 actor、真实反馈与共享参数依赖，以及完整失败/时间 law。自由修改预测 law 或自报 quality 并不提供这些证据。

## 六、保留的确定问题

### 1. 两份 START 的 uint64 精度记录问题

原文完整保留，不修改整数：

| 原件 | 保存的十进制 literal | 从保存 digest 前 64 位推导的检查整数 | 保存值−派生值 |
|---|---:|---:|---:|
| science/HEPTA_START.json | 6883673881193083000 | 6883673881193083123 | -123 |
| integration/gates/tool_receipts/AUTHORITATIVE_START.json | 13841529975992592000 | 13841529975992592168 | -168 |

这是保存 literal 与 digest 派生检查之间的差异，不能把派生数字回写成“恢复的原 provider fingerprint”。两份完整 256-bit request_digest、job ID、原 START/status 仍可关联。产物 bytes/SHA、TSV 小整数计数和状态字段的独立核对通过；以上证据损失不被吞掉，也不被夸成实际科学结果失败。后续新的回执序列化应让 uint64 保持原十进制字符串或无损整数；历史原件原样保留。

### 2. 原 qualification runner 的双错误保存缺口（SOURCE_ONLY）

精确位置为 progress_tail_ndu_v1/qualify_tail.py，invoke（第 35–60 行）。第 48–49 行捕获主异常后仅把 type/message/traceback 留在局部 failure；第 50–52 行的 poll/kill/wait 在 finally 中没有独立 cleanup 捕获。若第一次 wait/Popen 管理操作报主错、后续清理再报错，会在写第 59 行 RECEIPT.json 之前退出；主 failure 尚未落盘，外层只能收到清理错误。三个文件上下文退出也没有显式分离 close 错误。成功的原 63 次调用 failure=null，这个静态缺口没有否定其成功原件。

建议下一次独立维护 successor 最小地保留 primary 对象/traceback，逐项记录 cleanup，先落调用 receipt，再按原退出语义失败；不得因为修诊断而吞掉未终态 child 或当成功返回。有限回归可用 fake process 的主 wait 错误 + cleanup kill 错误、主成功 + close 错误、写 receipt 再失败等路径；这里只给设计，没有执行测试、修改原冻结源或派新 H。

## 七、对原目标的可复用性和仍未覆盖处

可直接复用的是：
- 已正式进入 crate 的有界 deterministic progress-tail 接口和完整 policy gap；
- caller 明示模型下 WAIT 交换后的状态约化，保留原物理预算、owner 操作和每次费用；
- exact-dyadic 准入、同一个控制计数器、原始失败前缀和 63 次固定资格记录；
- 与 stochastic 核并存的当前合并接口；
- 后继 empirical continuation 标定必须遵守的完整数学合同。

同时，现有 HCSN publication adapter 在 0b3 仍是 Git blob 5ac7195eb033144fefe013e6c6d788d5e92cf01c，8,804 B / 6ed338bf71d1ece130f35ab7e318dc1dbaaba8adb9bc5c629ae01285c7548de6，与此前全文已读父件完全相同。路径为 codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs；它只接受 TaskLossBackpropagation，NduCredit/EligibilityModulation 返回 LearningRuleMismatch。这是仍然有效的原合同，不能直接解除 guard 来冒充 NDU 训练采用。

本批没有证明“共同输入→实际四模态生成→外部质量/偏好→全局 NDU credit→受限 learner/adoption→下一请求实际消费”已闭合。新宏资格的四个请求相互独立、成功 law 确定，报价和 completion CU 固定声明，variance=0；calibration 又未执行。因此最短后继应沿现有调用/owner/learner seam 接合真实固定效用、信息 law 和完整 paid work，再检验合法 adoption 与下一请求 load/predict，而不是新造另一个模拟框架或放开信用来源门。

## 交付与执行口径

本包包含上述固定 Git 原文、完整目标子树库存、311 件已取正文、旧 lib before、两个独立审计脚本及其实际完整输出、输入前后 pins、两份 START 精度差异记录、逐路径覆盖表和完整源语义说明。

没有复制或恢复外部 23,773,000 B ELF；仅保留它在原 receipt 中的 bytes/SHA。没有把未下载的 158 件 science body、292 件 progress 子树文件、其余 64-commit 主树变化或原 26,292 路径全树记成全文审完。没有新增模型、曲线、求根、FD、优化、native、Rust 编译/测试、H 或普通 Git ref 写入。唯一写入为本次独立不可变审阅包。
