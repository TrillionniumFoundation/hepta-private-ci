# 固定 main 增量审计：f1ed9b4 → 31c959d

## 结论与范围

本次固定截止为 **31c959d1f5e25e6bd8399aba1e321dad7fbd489d**，不追踪它之后的 main。相对 **f1ed9b4708b50828590ca4a82996b8d679c01470**，完整 direct-tree 兄弟项比较得到：

- 五个新提交构成单父线性链。
- 仅新增 **10 个普通文件、2 个目录**；没有旧文件修改、删除、模式或类型替换。
- 十件新增正文／源码／元数据全部全文读取，共 **59,648 B、1,315 行**：2 Python、3 Markdown、5 JSON。两个 Python 中一个是保留的 V1 历史源码。
- 新进度是有理数 confidence-radius／缺失标签几何的两个纯函数，以及离散补全集和连续凸包的精确澄清。**没有新增 calibration actual、采样、模型、训练或部署记录。**
- codex-rs、experiments、tools、natural_inputs、旧 belief 源、两份连续 NDU 目录以及原 Law V2 六件均保持原 Git 身份。此前 canonical 227 项的 main 状态 **53 同字／174 缺路径／0 异字**，可由这些完整不变子树继承；研究分支的 133 已同字＋94 补齐是另一条记录，不能混作 main 统计。

本报告给完整增量覆盖和新增文件的语义审阅；它没有重新全文审读全仓旧文件，也没有执行任何源码。新增源码“有可调用函数”和“已经运行合格”是两个不同事实。

## 1. 精确截止与父链

本代理读取固定 commit、REST compare 和完整 direct trees；根曾直接观察 main ref 为 31c959d。本代理本次没有再次查询动态 main ref，因此不声明报告交付时它仍是最新 HEAD。

| 提交 | root tree | 唯一父提交 |
|---|---|---|
| f1ed9b4708b50828590ca4a82996b8d679c01470 | 13a758266ef86ef9027a6783816d816b9a757d0f | bdd036892a582be0d55c5c093a8b592c4c91dd3a |
| 6d2388b95aca87cd1f362b58741c0bb700932039 | 5a075a56a3d3d91e0a092730fe62a76cde5078d7 | f1ed9b4708b50828590ca4a82996b8d679c01470 |
| be094356f333b4122b19b75921cc9eacf16278bf | 0689a88ca72e36899a2746b354fea60dae8f2091 | 6d2388b95aca87cd1f362b58741c0bb700932039 |
| f256542d2e4c1b5b01bd4ab958f90a2d3463a69b | 60f96c06cea89c7fad26e87ac4ede7d22ab549db | be094356f333b4122b19b75921cc9eacf16278bf |
| 9acbef0c7fe035da85d398b96eb98e8d5bed498c | 84a0aa704ce2d1356a4e5011fd5f99e8e6147163 | f256542d2e4c1b5b01bd4ab958f90a2d3463a69b |
| 31c959d1f5e25e6bd8399aba1e321dad7fbd489d | d491c409356cb2415a101dbc332213dec03540ce | 9acbef0c7fe035da85d398b96eb98e8d5bed498c |

REST compare 为 ahead 5、behind 0，merge-base 等于固定 f1ed。其十个 added file 与 direct-tree 展开的全部叶子逐路径、blob、类型及长度相接，不以 REST 文件摘要替代树覆盖。中间提交的父链与 root tree 已逐件读取；完整 sibling 覆盖针对两个固定端点，不冒称逐个中间 root 都另做了一次全树审计。

## 2. 完整 changed-subtree 覆盖

共使用 **14 个不同的完整 direct tree**，全部 truncated=false。其中 8 件为本轮新读取，6 件复用已冻结返回；后者从原 immutable bundle 重新取得完整原返回，与缓存 tree 逐项相等。旧完整返回不是以摘要补猜。

| 比较层 | 旧直接项 | 新直接项 | 完全相同的兄弟项 | 变化 |
|---|---:|---:|---:|---|
| 根 | 56 | 56 | 55 | research 的 tree 身份 |
| research | 173 | 173 | 172 | continuation 的 tree 身份 |
| continuation | 62 | 62 | 60 | source_drafts_v1、theory_drafts_v1 |
| source_drafts_v1 | 1 | 2 | 1 | 新 rational_calibration_v2 |
| 新 rational_calibration_v2 | 0 | 5 | 0 | 4 文件＋history 子目录 |
| 新 history | 0 | 4 | 0 | 4 历史文件 |
| theory_drafts_v1 | 1 | 1 | 0 | Law V2 目录 tree 身份 |
| law_constrained_ndu_training_v2 | 6 | 8 | 6 | 2 个几何澄清文件 |

对完全相同的 tree SHA，不再展开其全部旧后代；Git tree 的完整对象身份保留了其中所有路径、模式、类型与 blob。所有发生变化的目录均继续展开到文件叶子。因此这是完整路径／类型增量证明，同时明确语义全文审阅仅覆盖本轮十件新增内容。

按此前完整 inventory 的相同计数约定，f1ed 的 39,841 路径＝34,376 blob＋5,465 tree，加上本轮 10 blob＋2 tree，导出 **39,853 路径＝34,386 blob＋5,467 tree**。这是已有完整库存与本次完整增量的合成，不是伪称本轮取得了一份新的全仓 recursive API 返回。

## 3. 新增文件全部全文读集

下表前八件位于：
research/ndu_portfolio_continuation_20261229/source_drafts_v1/rational_calibration_v2/

后两件位于：
research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/

| 文件 | B | 行 | Git blob |
|---|---:|---:|---|
| DELTA_REVIEW_V2.json | 8,948 | 216 | fc27337076ab4f78f8e92b4ba77bb8a0c26dfe09 |
| DRAFT_SOURCE_MANIFEST_V2.json | 1,778 | 51 | a0ac8822310d640dbca8ffff0031faad99e06688 |
| RATIONAL_CALIBRATION_V2_ZH.md | 8,676 | 163 | ede875af78d20687cdf613ddd2cca25f129388ff |
| history/DRAFT_SOURCE_MANIFEST_V1.json | 1,332 | 36 | d8f6c6ddb94b5d2f333f4ec763ba4822be625e62 |
| history/INDEPENDENT_SOURCE_MATH_REVIEW_V1.json | 13,749 | 268 | bb25e2f1ff56a3f80312711b3a04e4058fb80e38 |
| history/RATIONAL_CALIBRATION_V1_ZH.md | 8,050 | 155 | 00708dbb65ca1771285e3e726c8ce9138d922da7 |
| history/rational_calibration_v1.py | 5,401 | 148 | 59fc2cc6f41bcb571bfc15ac1bf24bcb51b56844 |
| rational_calibration_v2.py | 5,513 | 150 | a4cdf2cfd14213e10e8c76d420fca9ba763a23a8 |
| COMPLETION_GEOMETRY_CLARIFICATION_V1_ZH.md | 2,284 | 39 | 2aa51de3e1b9fb10c4563ecc785ec1205b27bc09 |
| COMPLETION_GEOMETRY_INDEPENDENT_REVIEW_V1.json | 3,917 | 89 | 15153205a4449e5fad093d06dc2d376b96552c84 |

全部 Git 内容返回的 UTF-8 长度与 direct tree 的 size 相同。manifest／peer 所列 SHA256 作为原声明保留；本次主要独立身份依据是固定 Git blob、完整原返回、字节数及精确文本差分，没有声称另运行 SHA256 程序或 AST。

## 4. Calibration 的真实实现进度

### 4.1 已增加的两项计算

rational_calibration_v2.py 只有 dataclass、Fraction、gcd、isqrt 的标准库依赖。两个公开函数均只消费显式参数，没有文件／网络／媒体／模型调用、NDU backup、状态提交或训练更新。

**confidence_radius** 实现了 Law V2 的行与访问次数共同预算半径的向上有理包络。其步骤是整数 ceil-log2、固定八项 log2 正级数及尾界、至多一次 32 位 dyadic 平方根向上取整，再截断到 1。n=0 返回 1 并保留空的对数元数据。参数门包括 K≤16、N≤2^31−1、n≤2^63−1、严格 Fraction 与 128 位输入限制；不以 float 近似 log/sqrt。

这是真实的函数源码进展，但输出是一个保守上界，既不是原超越数的精确值，也不保证固定 32 位网格下随无界 n 严格趋零。源码／正文明确不把 Fraction 运算当成恒定物理成本，也不声称全部中间整数仍为 128 位。

**completion_law_bound** 接收同一批已确认抽样的 revealed counts、完整预测分布与半径，保留全部未决质量，返回凸补全集合的距离、邻域成员关系、条件 law 误差上界以及较粗的成员界。它没有用预测标签填充缺失标签，也没有对 observed-only 部分重新归一化。n=0 明确采用全 simplex；邻域外的 membership-only bound 为 None。

两项结果分别保留 **statistical_premises_verified=False** 和 **true_law_coverage_verified=False**。统计过滤族、可预测访问、固定行律、已确认样本成员及 generation／历史／动作的共同预算仍是外部前提，算对一个半径不会建立这些事实。

### 4.2 保留下来的不利审阅和精确修订

原 V1 peer 的结论为 **MATHEMATICAL_FORMULAS_PASS_BOUNDED_ADMISSION_BLOCKED_R1**，不是已运行案例的失败记录。它指出 _probability 在检查分子／分母位宽之前先执行 gcd；因此任意宽但类型合法的 Fraction 会先进入超出注册位宽的 gcd 路径。合法输入的公式并未被判错。

V2 现在先核普通 int 类型，再拒绝超过 128 位，最后做符号、范围、gcd。本人用已保存 peer 的唯一 removed／added 条件块重建 V1 模块，所得全文与 V2 **逐字符完全相等**。因此 Python 行为修改仅在这一个准入条件块；所有有效输入公式、常量、dataclass、ceil-log、尾界、平方根和补全逻辑均原字保留。

旧 V1 module／正文／manifest／BLOCKED peer 都实际位于新树的 history 中。V2 的 PASS_SOURCE_MATH_DELTA_WITH_SCOPE 只关闭源码范围的 R1；其 ast_parses、函数调用、科学运行等计数仍为零。不能将该源审 PASS 改写成实际拒绝测试通过。

### 4.3 尚未新增的集成

当前仍没有 combined row-identity wrapper、固定案例实际 runner、独立 saved 算术消费者、process 资源／生命周期合同，或自然样本校准 actual。两个纯函数之间也没有自动验证半径和 counts 来自同一 K、N、n、δ、generation、历史、动作及 outcome schema；正文把这一点明确留给下一层。

“直接送入 NDU”一节给的是已有 Law V2 条件下的误差递推接口。Python 本身没有执行该递推，没有提供 terminal／cost error、没有取得自然覆盖，也没有据此接受模型更新。这是已有推导到基础算术实现的一步，尚未接成 encoder→真实条件 law→NDU→actor 的正式运行链。

## 5. 离散补全与凸补全：本次澄清的实际含义

对 n≥1 个已确认抽样、已揭示 counts k、缺失数 m，真正可能的完整经验分布是
\[
D=\{(k+r)/n:r_i\in\mathbb Z_{\ge0},\ \sum_i r_i=m\}.
\]
实现计算的集合则是
\[
C=\operatorname{conv}(D)=\{s\in\Delta_K:s_i\ge k_i/n\}.
\]
m>0 时 C 的顶点对应把全部缺失标签放入一个类别，均属于 D；m=0 时两者都是同一单点。因而凸包等式正确，但一般 **D≠C**。

精确公式
\[
d_{\rm TV}(q,C)=\sum_i(k_i/n-q_i)_+
\]
是到 C 的距离。n=1、k=(0,0)、q=(1/2,1/2) 的反例给 d(q,C)=0、d(q,D)=1/2；此反例只在正文／纸面审阅中出现，没有新增执行案例。

这项区分不破坏保守覆盖：真实完整经验分布属于 D⊆C。若原统计事件给它到真实 p 的 TV 误差≤ε，则 p 到 C 的距离≤ε。再由 diam_TV(C)≤m/n，
\[
{\rm TV}(p,q)\le
\min\{1,\epsilon+m/n+d_{\rm TV}(q,C)\}.
\]
当 q 也在 ε 邻域中，可用较粗的 min(1,2ε+m/n)。缺失可以依赖结果；但**尚未确认是否发生的抽样不能计入 n**。这是保守的凸外包络，不是补造实际标签。

原 Law V2 正文 ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e 与原独审 59230369ec0fe9c7f09d8d6877f21c69de7022f6 在六个未变兄弟项中保持原字。本次两件新附文把含义补明，没有覆盖旧正文、抹去原措辞或创造新的统计覆盖事件。本人全文读了两份新增澄清，旧 Law 全文则沿用先前审计，不计本轮重新逐式审阅。

## 6. 原架构、训练及 canonical restoration 是否受影响

以下子树在固定端点完全相同：

| 路径 | 不变 tree SHA |
|---|---|
| codex-rs | 899b9ba2c526fecd19c99c462736d79f7cbf3166 |
| experiments | cec5343fc5f6b7c793aacf3e5390a969c704d967 |
| tools | 1a0821e1fa4756331d2f138b7d9b5270e80d8127 |
| continuation/natural_inputs | 4a878346371c28623c2c5a5d9718812e651c8712 |
| source_drafts_v1/exact_finite_belief_core_recovered_v1 | d2fed16fb684c405f8ca4091cb9c66938ef5997f |
| continuous_ndu_control_v1 | db6fc6c7bf1df020cf00fa9305ce9df68843ab8a |
| continuous_ndu_portfolio_v2 | ca52daea6ad501ad7998daa5ea09ae72d1838233 |

因而此次没有修改既有 Agentd／owner、模型入口、NDU 训练器、HIA/runtime 或 exact belief 实现。新增 Python 是研究目录内的基础函数，不能因为文件已进入 main 就称正式产品调用链已连接。

此前固定 canonical RESTORATION_MAP 的 227 行中，3 行位于 experiments、2 行位于 tools、222 行位于 natural_inputs；三个完整祖先 tree 都不变。由此 main 的 53 同字／174 缺路径／0 异字判断仍成立。这是完整祖先身份的继承证明，不是重新逐文件 file-stat。研究分支 f2e1a33219bde7a7f3c988ddbda7807435cea2ea 的 133 已同字＋94 增补是独立恢复记录，本次不动该分支，也不把它的计数移植到 main。

此前固定训练审计中的 24 更新／384 次反传及不利语音结果所在旧来源没有变化；本轮没有重读它们的全部实际原件、没有重分类其结论。新增 confidence 半径源码不提供新的训练改善、自然分布识别或语音弱信号修复证据。

## 7. 可实现的下一步与本次不作出的批准

最小下一步可围绕这两个纯函数单独注册有限资格：固定原输入与域拒绝，独立核 ceil-log 的双侧整数比较、根的相邻平方比较、全部 completion 边界；显式保存原输出、来源和失败。资格消费者应核算术关系而非把同一候选输出充作独立 expected。它无需先调用模型或重跑旧训练。

在正式统计使用前，还须增加同一行的身份连接：从同一个 counts 长度导出 K，用同一 N、n、δ 求半径，并把 generation／历史／动作／outcome schema／抽样成员和共同预算一起绑定。该连接仍不能自行证明真实覆盖；两项 verified 字段不能靠成功返回改成 True。

这两步分别是“数值实现资格”和“来源／统计前提连接”。本次没有实现或批准它们，没有把 source review 变成执行授权。

## 8. 保存与未执行范围

- CHANGE_MAP.json 保存完整父链、14 个 tree 的逐层兄弟项、10 个新增叶子、全部读集、V1→V2 精确模块重建及 canonical 继承映射。
- ALL_GIT_ORIGINALS.json 保存完整六个 commit 原返回、REST compare、14 个 direct tree 原返回、十份完整 blob 原返回，以及用于恢复旧 tree 原文的两个 immutable bundle 读取返回。不存在仅摘要代替文件的条目。
- 本轮不修改 f1ed 旧报告或任何原源，不写 tree、commit、ref、PR，不调用 H、本地 shell、项目／模型／数学程序，也不解析 Python AST。
- 允许的写入仅为独立审计文稿、索引及完整 Git 原返回的 immutable blob；每件均完整 fetch 回读后比对相等。

结论是 **完整增量覆盖＋新增源语义审阅完成，实际 calibration 仍未执行**。没有将 source-only 状态升级为自然样本覆盖、训练成功或全模态模型资格。
