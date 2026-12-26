# main 五提交增量独立审读

审读者：`/root/repo_audit`。固定范围为 `ace1a657dbf6fb6782db82fac17465eb04e18c9d` → `2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3`，不以随时间变化的 `main` 代替。

## 结论与实际覆盖

在本次审读范围内，没有发现阻止原样保留这些研究目录的数学、报告或接口问题。新增材料提供了三项有用约束：真实预训练语言模型上的前向权重编辑在固定小样本上没有取得目标成功；相同可编辑坐标的 BP 取得有限成功；八状态仿射控制器的一维解析解和固定网格最大 margin 可以精确求出，但对另一条来源 law 的质量退化仍存在。不能把其中任一结果合并表述为全模态 Hepta 模型已经完成训练、实现总体最优，或证明 BP 没有必要。

Git 比较是 ahead 5、behind 0，merge base 等于固定起点。74 个变更文件全部位于 `research/wsp_continuation_20261225_3b67/`：73 个新增文件，以及 README 增加六行目录表。没有生产 Rust、依赖锁、工作流或原有研究源码变更。五个子树的递归 inventory 均未截断，73 个 blob 路径与 compare 的新增路径集合完全相同；本次还按 Git tree 编码独立重算了九个根/嵌套 tree 对象身份。

本次完整取得并审读 25 个报告、协议、公开结果和源码文件，逐文件核对 Git blob、SHA-256、长度。另 49 个新增文件只核对目录元数据，**未读内容**。Pythia wrapper 内嵌六份上游源的 blob/长度与其内嵌 manifest 一致；其中仅对实际 TP0、TP0+、相关辅助函数及参数应用/回滚函数作语义审读。未读取原私有科学 ZIP、模型权重或 patch NPZ，也没有复验其中的原始数值数组；公开的 `INDEPENDENT_AUDIT.json` 是被审材料，不能当成本审读者重新执行的原件核验。完整范围见 `FETCH_MANIFEST.json`。

## 1. Pythia：真实权重编辑，结果仍为有限负结果

[固定报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/pythia_same_support/REPORT.zh.md)及 [SOURCE.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/pythia_same_support/SOURCE.py)使用真实 `EleutherAI/pythia-14m`，固定 revision `cf967c0a9a04383db6f7b1108d86b2962634b4ac`。它编辑既有模型最后一层 MLP 的参数，不是用仿射玩具代替预训练模型。但六个任务是人工指定的 next-token 反事实目标，例如把常见答案改成指定另一词；目标命中不等于事实正确率或一般语言能力。

BP 从原 checkpoint 出发，恰好使用 TP0+ 的同一神经元 128 个输入权重、一个 bias、128 个输出权重，共 257 坐标。32 步 Adam、学习率 0.05、正例 NLL 加负例 KL 预先固定。wrapper 明确核对 BP/TP0+ 支持相同，检查所有支持外参数保持原值、每次应用后的完整回滚。直接编辑调用原上游 `template`/`template_plus`；上游两个函数使用前向激活、固定 scale 网格和线性代数，没有调用它同文件中的梯度方法。wrapper 对允许 BP 之外的 autograd 调用设置拒绝守卫。

已发表汇总中，两个 TP0、TP0+ 都是 0/6 目标命中、0/24 未见前缀命中；相同支持 BP 是 1/6、4/24。按开发规则只选择一项 BP、五项原模型，不能将 24 个相关前缀当作 24 个独立任务。开发选择还使用了 BP 已训练的正例前缀和 KL 负例；这不是一个独立的拟合外 validation。源码确实在计算四个测试前缀和另一组 preservation prompts 之前固定选择。未见测试集用于选择的接线。

构造成本也要分开：TP0+ 六任务合计约 0.624833 秒，BP 约 9.574308 秒、192 次 backward；整体还包括 1,770 次 forward、5,004 个序列和 52,350 个补齐后的输入 token 槽。相同支持不代表相同 L2 扰动、样本使用、FLOPs 或优化预算。reverse/random 继承 TP0+ 的构造，不能把每行 parent-inclusive 成本相加后再当作独立耗时。依赖与模型准备、失败尝试有单独账目，不能混进单次权重编辑时长，也不能从此单次测量推断普遍加速。

**小型复现文档差异：**`SOURCE_AUDIT.md` 保留准备阶段的 `--output`、`--deadline-seconds`、`--model-dir`、`--install-deps` 说明；实际归档 `SOURCE.py` 的 `main()` 不解析这些选项，而以固定 `SimpleNamespace` 启动，并会在缺少四个小依赖时自动尝试固定 pin 安装。实际成功环境中四依赖均已存在、未由该 job 安装，因而不影响已报告实验。今后复放应明确使用归档 wrapper 的真实入口和已锁环境，不照搬准备稿命令。这里仅记录差异，没有修改历史文件。

## 2. 同一 READ 标量：BP 不是不可行

[SCOPE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/eta1_scalar_bp/SCOPE.zh.md)、源码和完整结果把比较限定在已经曝光的八个来源状态、同一 `η=1` 控制合同、同一个 READ bias。这里的 η 是风险控制阈值，不应与本轮其他研究的 entropic risk-aversion 参数混为一谈。

两条 BP 路径各 64 步，四个预定 checkpoint 各检查 raw F64 和 Q48，共 16 次表示资格。CE 所有固定 checkpoint 都是 7/8；squared-margin 的 64 步在两种表示上都是 8/8。解析 reserve 候选也达到 8/8。这推翻了“这个同支持目标只能前向编程、BP 无法做到”的解释。

解析 reserve 候选偏移较小，而 margin64 使用更大的偏移并获得更大 margin。它们对应不同目标，不能仅按权重 L2 或成功后循环时长给出统一优劣。报告保留 128 次 backward、冷导入/优化器创建及 136 次 actor/codec 资格调用；失败 checkpoint 没有被错误赋予原固定策略的完整 PMF 或 J。未发现把 surrogate 成功当成真实 action 成功的接线。

## 3. 改风险合同与最大 margin 的准确范围

[η=1 证明与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/risk_control_eta1/PROOF_AND_SCOPE.zh.md)明确修改终端解码中的风险阈值和两个风险特征。旧 η 下正支持终端状态的 STOP/SUBMIT 冲突仍然成立；新合同的成功不反证旧 159-parameter 固定解码不可能性。四臂从旧 η/零 bias 的 6/8、单独改 η 的 7/8、单独改 bias 的 7/8，到两者同时改的 8/8，区分了两处必要变化。

READ 候选只改 159 参数中的一个坐标。根门 `K32=427465620` 是独立控制量，不是这 159 参数中的“第 160 个已训练参数”。保存的 LP dual 用来核对来源列和解释有效价格，源码明确不把 dual potential 当作新的 actual159 forward；没有实现完整动态价格控制器。

[最大 margin 证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/eta1_maxmargin/PROOF_AND_SCOPE.zh.md)在同八行、同一 READ 轴、半径内 Q48 网格，比较 exact-affine 与 F64 实际加法的共同 margin。所有可变间隔归为 `L+b`、`U-b`，固定间隔为 `C`，因此连续上界是两斜线与常数的下包络。交点两侧两个相邻网格点加其外侧排除上界，足以证明本实例的唯一全网格最大值；F64 加法通过相邻数与 ties-to-even 区间另外核验。已发表有理数证据中，所选点严格优于另一候选和外侧上界。

所选 `k=19129849214024` 的共同 margin 约 0.0182689266851，连续上界差 `5/9007199254740992` 被保留。它不是全 159 维最大 margin，不是任意 F64 参数的优化证明，也不会在动作不变的来源路径上额外提高 J。固定行逐分数扰动小于 margin/2 的鲁棒性，不等于新输入的语义或特征泛化保证。

## 4. 两条 law 的负结果是当前限制

[root_robustness](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/root_robustness/README.zh.md)固定 continuation，只改变根部 WAIT 概率 q。分别相对每条 law 自己的 STOP 基线，primary 的改善斜率为正，而 secondary 的斜率约 −0.0171769141。于是任意 q>0 必使 secondary 退化；同时要求两者不退化时只能 q=0，相对各自基线的 maximin 改善也唯一取 q=0。

这个推论不需要再跑策略或采样。它不等于绝对 J 的一般 maximin 解，也不排除其他 continuation 可以改善两条 law。新额外单次费用 δ 的临界值来自固定额外调用数 `6q`，属于价格敏感性，不是硬件实测价格。最大安全根格点仍继承原 K+1 拒绝证明；新脚本没有重新证明未读的所有格点。两条 law 都已曝光，因此这是事后代数限制，不是独立确认。

## 5. HIA 原生结果只覆盖已绑定的仿射片段

[native/REVIEW](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3/research/wsp_continuation_20261225_3b67/risk_control_eta1/native/REVIEW.zh.md)、`qualify.py` 及公开结果一致：四臂各八行，加三个非法输入，产生 35 次 owned 调用。每行 218 个 Q96 输入字，返回的前 200 字节含 action、tie mask 和六个 Q192 score；另 32 字节为工作区，不被冒称为语义输出。short extent、非法 mask 和超域输入分别以状态 10、11、12 拒绝，输出保持原 sentinel。

HIA admission/evaluation 采用同一 artifact 自比，`unchanged` 是语义/工作负荷检查，不是优化收益；formal evaluation 的原生工作也不包含在 35 次 owned 调用里。归档原生资格报告只有两个编译服务模块的独立源码字节核对，不是全编译器实现的普遍正确性证明。固定八行的精确分数一致没有覆盖 encoder、完整 resident provider、RNG 独立性、K/η/weights 的联合生产发布或新物理成本进入 NDU。

README 的另一条链接指向外部 `Hepta` 仓库 `f54616877f0b10e59965199dfd16296432c47528` 的独立 maxmargin 实现。本审读没有读取该外部原件或复核其“32 优化器 + 8 仿射、324 编译源”声明。应保留链接的原有范围，不能把它算成本次已审原生证据。

## 原样合并信息

`MERGE_OBJECTS.json` 给出五个新增 `040000` tree 和 README `100644` blob 的精确对象身份。它们来自固定 head 的 Git inventory，不是本地重新构造的科学源。接收方应确认五个目录不存在或已完全相同；README 旧 blob 应为 `29157c1903989061252691c4a0c146d5ff00e03c`，若接收分支已有其他改动，应合并六行而非覆盖。不要用来源根 tree 覆盖研究分支其他工作。本审读没有创建 commit/tree 或移动 ref。
