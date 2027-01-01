# Hepta 固定 71deb 主干增量：独立只读审阅

## 1. 截点与完整目录

本审固定 `b522bef4f0ada9ef69d2dd1d93fc8b44388cc7fc` → `71deb99e030db5a80feeb134f66a7137801a294c`，后者是根代理在 2027-01-01 13:05:46 UTC 直接读取 `git/ref/heads/main` 的截点。目标 root tree 是 `7f071e62433bbc4d060dc6f2429a8bc3987d2aaa`，唯一直接父为 `bd80db18abd5f1def3cac26b8df2341c6bafca4e`。Git compare 为 ahead 61 / behind 0，merge base 正是 b522；其 300 文件列表只作导航。

复用并重新验证 b522 的 8,995 个 tree 路径，再取回 93 个新独立 tree 对象，完整闭包为 **63,612 条非根路径、54,546 个 blob 路径、9,067 个 tree 路径（含根）、7,365 个独立 tree 对象**。缺对象、重复路径及 Git tree hash 不符均为零。元数据所记逻辑 blob 总量为 1,326,521,209 B，不代表本轮下载了整个仓库这一字节量。

精确增量为 **540 个任意类型路径，446 个 blob 路径＝434 新增＋12 修改＋0 删除**。所有 446 后像与 12 修改前像均已取回；共 458 图像、454 个独立 blob，逐份长度、Git blob SHA 和 SHA256 相符。新/改后像合计 17,632,064 B；454 个独立取回对象合计 17,860,971 B。8 个 codex 变更全是 Rust，且全部属于 `codex-rs/hepta-neuron`。

先前的 `dbe48fa998844c793733e55262d8b57f49df96ab` 是旧 PR base，不是最新 main。其 compare 明确 behind 3039 / ahead 0。本审保存该纠正，不把祖先锁文件当作当前主干生成物。纠正原件 Git 为 `7d83faab8cb7e1070599af55584c93c9cdf6e863`。

## 2. 对正在收尾的 PR8937 的具体影响

本区间没有改变 `MODULE.bazel`、`MODULE.bazel.lock`、`codex-rs/Cargo.toml`、`codex-rs/Cargo.lock`，没有改变 `.github` 或 `scripts` 子树，也没有新增修改 Agentd/Memory/worker 生产路径。因此没有发现可替代当前正在正常生成的锁的同输入新主干锁，也没有理由借本次主干审计改变 PR8937 的固定 b38 来源或其门。

共享 HIA 接线有实质变化：`hia/toolchain.json` 注册 `neuron_phase_belief`，模块数由 189 增至 190，并新增 `hia/neuron_phase_belief.hepta`。这属于 71deb 的新来源，**不能把 PR8937 固定 b38 的 189 模块合同直接改为 190，也不能把 71deb 构建记录转移给最终 HIA current bindings 后像**。以后正常集成新主干时应按当时真实共同来源重新绑定。当前仅做差异和适配风险说明，没有 merge、ref、锁文件或生成器修改。

## 3. Mixed 五核：已有实际普通测试与来源续接

生产修改集中在 `cell_mixed.rs`：在原 Sparse / Temporal / TemporalV2 之外加入 Program 与 PhaseBelief，并为 checkpoint 增加对应 typed variant。转换保留原 definition、配置、运行时、状态摘要、预算和候选信息；不同 checkpoint kind 仍拒绝。混合分派将时序、状态和计算委派给具体内核，不是调用方任意切换同一持久分区的类型。

我全文读了该生产文件和三个新增测试文件；四个修改的原测试文件读了全部变更 hunk。新增六方法分别检查 Program/Sparse 与 PhaseBelief/Sparse 冷重开、错 checkpoint/表/速率拒绝，以及 pending readback 保留原年龄、原 deadline、原请求和 DENY_ALL。迟到结果仍 abstain；冷重开不等于重新推理。Phase 首个零 elapsed fixture 的 Q24 恰好可表示是该固定输入的解析性质，后继非零 elapsed 检查没有被改成普遍 Q24 主张。

原作者 R6 的实际记录是 **516 pass、0 fail、1 nextest ignored**，六个新增方法各一次通过。原测试命令耗时 50.981852708151564 s，监督总 wall 53.997293582884595 s；后续 scoped Clippy 成功但保留四条未改上游 warning，fmt 成功。它不是全 workspace、全 feature、Windows 或 HIA 新后端的统一资格。

`QUALIFIED_SOURCE_R6.json` 的八源与本次八份完整后像逐字相同；27 份外部 fixture OID 与 71deb 一致。所列另外八项默认依赖树/manifest/锁/config 保持原 OID；hepta-neuron 原树 `7b14a7…` 正是 b522，71deb 的 `5b0d55…` 来自这些八文件变更。516 行原 JUnit 摘录被只读解析，全部 error/failed/skipped 标记为 false，六个新增方法均在其中。这是保存记录和输入身份核对，不是本轮重新执行 516 方法，也不自动证明当前整棵 71deb 构建。

原失败历史应保留：R3 编译错误、R4 509 pass / 1 fail / 1 ignored 的初态非 Q24 断言错误、R5 510 pass / 1 ignored，均不能重标为 R6。

一个未作运行断言的可移植性风险：新增 `cell_phase_mixed_recovery_tests.rs` 在 reopened journal 仍活着时用 `std::fs::read` 另开 journal/witness 句柄做字节不变检查。其源码形状与此前 Windows 强制锁下第二句柄读取的问题相似；本轮没有执行 Windows、没有新失败日志，也没有将此风险当作已经证实的失败或改动生产锁。若后续 Windows 门触及此方法，应优先核同句柄 snapshot/owner 生命周期，不能删除字节和原 deadline 断言。

## 4. Phase HIA：隔离编译及完整构建，尚非数值行为资格

新 `.hepta` 的 Git blob 为 `e6094b9d7f16dfe103a17a98dace3824f279a52d`，54,770 B，SHA256 `beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676`。固定 compiler revision 仍为 dc7c2d…，并非为该模块放宽 selfhost 上限。

旧首门实际因四结果 helper 超过锁定 selfhost 的三结果上限失败。独立 V2 lowering 展开五个四返回 helper，保留原算术顺序、常数、传感器顺序和 f0；输出 17 函数、每函数至多一结果。保存的静态映射与后续独立诊断记录支持这一修改范围，不能取代实际数值运行。

证据有三个不同阶段：失败的完整 attempt01；V2 的隔离真实 B3 编译成功（0.238203399 s runner；native 编译 126,335,897 ns）；之后完整 attempt02 的 **190 模块＋两 platform** 构建成功，builder 24.098386701 s，gate 26.545862682993175 s。中间 `LOWERING_REVIEW_ZH.md` 写“完整构建待后续”是其原时序，后来的 RESULT/README 记录完整构建终态，不能把两份历史状态互相覆盖。

本次已持有两份原 tar.xz（672,416 B / 703,544 B，52 / 58 成员），逐成员流读取和长度/hash 清点完成，不执行其中产物。ABI/低层来源和两个阶段原件均可核，但 **Phase 数值入口、Rust safe bridge、owner 调用在该构建门仍为零**；旧 shared-library 数值调用不迁移。

ABI 要求完整 p4 F64 位模式、时间/序号/模型身份恢复。`1e-12` 归一化容差与 F32 参数域属于该独立实现；不能宣称自动继承本轮另一个 Python/native 的 `64*eps` 修复。更不能由 build-only 推出冷恢复位等、物理性能或业务采用。

## 5. Gaussian：新增真正的固定长流数值完成，和旧 R2 分开

本截点的新 `pred_gaussian_node_binary_r2` 已有作者实际成功结果，不能仍一概写“Gaussian 后续零执行”。其固定面板为三先验×常量/交替×两极性，共 12 条长度 64 的结构流；不是 12 个独立随机样本。它记录两算法各 768 步、总 forward 1,536、Gaussian 下一预测 12、原有理参考比较 1,524、拒绝 48、完整状态帧 1,560。没有新随机轨迹、训练、native 或 owner 操作。

原科学 driver wall 8.244833270000527 s、CPU 6.449431453 s；wrapper wall 8.691080976001103 s、CPU 0.192657632 s。这些截点不能相加冒称统一端到端性能。其 1,524 比较使用原冻结参考及原门：累计 evidence 相对 2e-11，其余绝对 2e-12。不能把 near-zero covariance 的相对显示误差当作新的通过阈值。

早先 trace codec R2 的 **450/450** 是另一个实际序列化/位保真门：99 个旧完整 JSON 帧、66 raw-word 向量、零模型。固定 constant/alternating 支持数 `t(t−1)+2` 给 25,496,920 B 上界；它不覆盖任意新随机流。随后 binary R1 发生 `encodings.cp437` 惰性导入造成的外层失败；binary R2 保留该失败并只修封套预导入，不改九项科学/codec/协议输入。只读复核第一版也有相对阈值解释错误，第二版修 checker 后通过；均不能改写原科学历史。

我全文读了本次结果论文、完整 public result 和保存结果复核 JSON；未重新求滤波、参考或 1,524 个误差。公开 scalar ZIP 105,394 B 的 8 成员已 CRC/逐字节读回。它 **没有** 23,692,889 B 全状态 trace；原 primary 24,412,200 B、closed 24,692,655 B 的身份仅在本截点公开记录中有完整 hash/保管声明，本次没有新取回这两大包。

这与本线程此前完整恢复的 **29,269,170 B** Gaussian native/VM 原包不是同一次运行、同一源或同一 archive。旧 793 native / 23 VM 与本节 1,536 Python forward、1,524 比较不得相加为某个版本的资格。旧大包完整恢复也不能冒充新 24.7 MB 原件已恢复。

## 6. NDU/Gamma/renderer 的状态不可合并

* **Gamma history95**：新两次观察 Bellman 候选及独立 P512 参考仍 source-only、原六方法零执行。完整 73 histories / 91 states、182 candidate backups、218 reference backups、有限工作预留都是源码推导，不是实测调用。证明只覆盖冻结 Gamma、传感器/时长/费用与原 unit-step NDU。物理 sensor 费、自然校准和严格观察收益仍未知。其概率桥使用完整父/子 evidence 与 TV 外包围，没有将 retained 归一化伪作全后验。文中的 source acceptance 不授予实际运行或生产采用。
* **Active455 ordinary6**：另一个原普通套件实际 6/6、unittest 0.035 s、监督 0.1863278069977241 s、exit 0。仅三个测试自有 SQLite 事务；没有 ActiveSession、模型、生产 bank、renderer 或 Work。其 34 个原字节 carrier 本次可完整重组为 2,170,789 B 的原 ZIP（468 成员），整包 SHA 与所有 CRC 相符，不需要重跑方法。
* **Bank continuity diagnostic**：后来的唯一 ordinary6 是 **5 pass / 1 fail、exit 1**；`json.loads(raw)` 把 version tuple 还原为 list，导致完整文档比较失败。源级修正方向不等于已经修复并验证。更早真实 compose 已支出/尝试 Work 20,470,936、四次 model load 和参数观察/编辑后失败；forward=0 不代表零模型准备费用。保管成功不把 compose 或该诊断改成通过。
* **HIA serial2**：context/candidate/core verify/emission 成功，唯一 evaluator **timeout / exit 124**，stdout/stderr 都空。实际 VM/native 入口次数未知，不能填计划 24+24，也不能填零；没有 measurement、完整 cost ledger、独立 postcheck 或 adoption。八个公开 carrier 本次可完整重组原 1,914,478 B /145-member ZIP并通过 SHA/CRC；九合同 artifact 收齐不包括 diagnostics 间接引用但冻结 collector 未列的 source_map，也不包括 Git 中未公开的私有响应。

这些新增源码及状态使具体接口问题更清楚，但不构成跨 Cell 全局训练收益或一般 NDU 最优性的新完成。

## 7. 纯理论增量与适用条件

全文静审下列论证，声明域内未发现必须先改的公式错误；没有运行其配套程序。

1. **联合 C4 cutoff**：对任意相关 16 状态先验，逐项非负核界给快轴 uniform × 已传播慢边缘，不能改成全 16 均匀。共同非负 likelihood、正 evidence 下的相对误差不含 1/evidence 放大；多步应保留乘积相对界，不能无条件相加逐步 TV。8.5e-18 只界定 cutoff 近似部分，不包含全部 F64、慢轴、改变动作或改变观察时点的误差。
2. **有限可观测律**：q 阶精确实数 Gaussian 对声明次数内多项式积分准确；连续后验与离散节点在参数空间 TV 仍为 1。应比较有限未来可观测律/价值而非混淆两者。33阶对指定 T=64 矩及下一观测的次数够用，不给无限历史或实际舍入的自动保证。19 项明示反例原结果属于作者已有精确控制，不是本次新实验。
3. **行动收益与递归改进**：概率/数值误差经有界效用的 TV 桥，需候选和 baseline 同目标及全成本；proper score 改善仍可降低实际阈值动作收益。跨代 Hoeffding 命题明确完整过去、候选预冻结、独立任务块、镜像整组、全候选/族联合预算及选择后的部署条件均值桥。它不证明改进器一定找到收益、样本本身独立、任意漂移或无限递归增长。
4. **控制残差**：Itô 恒等式保留同刻事件顺序、触发与释放两种拼接、终端误差及实际控制偏差；真鞅/可积与覆盖全部可达域的界不可省略。有限网格 PDE residual 不能直接代入全域性能界。
5. **共享事件概率预算**：KL 两事件分解和固定 δ 倾斜在已知模型、匹配弱漂移/信息合同内成立；零/一事件概率、ε=0、受限动作另处理。概率约束不是硬上限；每步重新压条件风险会改变原问题。资源卷积是源级有限推导，现有树程序尚未增加该维度。
6. **无信息等待**：负效用下收缩折扣可使有正费用的等待提高该 NDU，却不带来信息；有限停止最优可能只有上确界不取得。随机时长的效用平移不能沿用确定阶段公式。这解释目标设计边界，不否定固定两次观察的有限 Bellman 问题。

## 8. 旧可微 HCSN 恢复的数字口径

新目录还恢复固定 c34 的可微算子子集，原作者定向 **721 checks /39 calls** 和原完整 **82/82** CPU 方法分别有保存结果。只改 `operator.py` 的初始稀有 Gaussian 区间与一阶 log 商判定；原39调用14.790077319 s wall /12.066589457 s CPU，原82方法33.348101891 s wall /29.683267575 s CPU。不是新的大模型训练或完整连续域保证。

当前发布布局是静态选择的31件子集；已执行冻结输入是99件，并需外部历史 ZIP。缺该 ZIP 的主干 checkout 不能直接声称完整复现82方法。本轮只核保存 JSON 和说明，没有执行/重算，也没有恢复该2.22MB完整原运行包。`CURRENT.md` 中旧75 tests、18 fits、72 updates、90 checkpoints、528 checks上方明确P0来源缺失；应继续作为旧报告数字，不能借本轮82方法补认旧资格。

## 9. 保全、阅读范围与实际工作

完整原件 ZIP：`Hepta_Main_71deb_Fixed_Cut_Complete_Delta_20270101.zip`，**14,278,276 B /488 members**，SHA256 **b9a72d08fc853a3185f3ec83b622f112aeffcd65d68226f6582e570d699f46b1**。Library v0：`libfile_fde3_f-ded8715c34b88191855b27b202992fad_8da960a3c0b48191a74898256d846263`；本地 xattrs 已回读。

该 ZIP 包含全部458图像及完整元数据/失败回执；后续的内部 archive/custody 只读核对和本审阅另存小附包，不覆盖原 ZIP。Active455/serial2 完整 ZIP 已作为原 base64 carrier 字节包含在458图像中；它们不同于未取得的新 Gaussian 全状态包或 mixed R6 完整13-member运行包。

`SEMANTIC_READSET.json` 逐份列明全文、变更 hunk、结构字段核对和仅字节保管。完整446后像下载不等于446件全文语义审；特别没有逐行审核全部95件 Gamma核、完整生成 HIA算术、全部训练/encoder实现、环境manifest和大数据行。原件可复核，结论仅落在已读范围。

本轮实际执行仅元数据/文件解析、标准 Git 对象身份、压缩容器和归档检查。保留一次 tree API 只读失败、基线文件名错误导致的 metadata verifier exit1、打包 empty-list 类型检查错误、嵌入 ZIP 两种 carrier 字段差异导致的只读 checker exit1；对应更正与终态均记录。它们不是科学失败/重跑，也不隐去。**新科学、模型、项目编译/测试、HIA刷新、仓库代码导入、ref 写入均为0。** 最终 HIA 后像独审仍是独立待办，不被本报告提前接受。
