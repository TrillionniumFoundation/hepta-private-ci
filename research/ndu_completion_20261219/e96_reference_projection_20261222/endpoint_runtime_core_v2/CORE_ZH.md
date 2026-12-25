# Mixed96 双参数端点核心（源码冻结，尚未执行）

本批只提供三处直接替换：`e96_bias_edit.py`、`e96_staged_decision.py`、`e96_backtrack_runtime.py`。不创建新的 owner，不改已冻结的原 64 维实验、baseline cache 或任何实际结果。独立候选形成阶段已实际完成；本核心没有启动端点计算。

## 固定输入及调用前提

调用端须完整核验已保存 mixed96 的 24 个候选、原 strict proof/slot、实际 sparse INPUT/CONSTRUCTOR/CHECK/MAPPING、原 STEP600 和真实 H 成功记录。当前实际词表的 MANIFEST 为 `574b6a434d09ac2587c0c530eedbfb3df3f2e938e197e4085fe21959304b46b9`；其 24 项均 qualified，不能换成在 USPS 上重选的词表。

参数顺序固定为 `theta.image_refiner__2__bias[64]`，然后 `theta.image_refiner__0__bias[32]`。rho=r=1/16、t=2^-k、k=0..7 保持已预先固定的值。所有候选均从同一 seed 的原 STEP600 出发，不从此前接受点累计更新。新 32 字的原始身份对应 E96_RESERVATION.json 的 fixed_weight_binding.full_model_identity；它不是 hidden 激活，也不是成本延拓文件中的推定字段。

所有有限字值半裕量、实际盒和 full96 根预测须先由已发表 e96_pair_slot.verify 核验。这里接入实际模型时再核完整 21 角色的原身份、两个目标块的原字与候选 SHA；本核心不重复一个新形成算法。

## 两角色切换及故障

E96BiasEdit 持有两个明确 CPU float64 参数对象、两个原值 clone 与两个候选 clone。每个 role call 依次 copy 64 字块和 32 字块，分别记录 attempted/returned/validated。完整 origin trial 仍有 2069 次 role call，cache hit 仍有 1045 次；实际参数 copy 数分别为 4138、2090。这些不是 forward MAC，也不冒称一条硬件原子指令。

前后完整身份要求其余 19 角色固定。候选 copy 发生部分失败时，保留每个已尝试/已返回事件，永久 poison 后继 candidate。只允许恢复本 edit 持有的两个块，且恢复前仍核其余 19 角色未变。成功恢复也不清除失败或将 trial 变为成功；不能恢复的情况留失败。新接口没有扩展原 HIA 64 字 ABI，也不承诺跨两块原子性。

trial finally 先尝试恢复，再独立尝试写 MODEL_ROLES；恢复失败不会直接跳过角色事件保存。保存错误另列 cleanup_errors，原 primary 错误保持。若模型身份本身不能读取，报告保持未完成而不编造恢复成功。顶层 finally 仍须沿原执行器核完整模型、observer 和输入首末字节。

CANDIDATE_BIAS.npz 必须恰含 `image_refiner_2_bias[64]` 和 `image_refiner_0_bias[32]`。两个 payload 均是已核字值；未来父端须独立核两个 member，而不能调用只识别一个块的原 candidate_bytes。

## 原五门与 full96 Armijo

e96_staged_decision.assess(summary, proposed, observation) 保留原完整 512 行 cheap 门、原物理整数 MAC 恒等式、原区间 CE 与 null 规则。先核实际 quality 非减、pixel error 非增、物理期望 MAC 非增。任一 cheap 门 false 时 root CE/Armijo 均是 null/not_evaluated，不能把未算当 false 数值或零。

三项 cheap 门全部 true 才消费原完整 512 行 CE。仍要求 root CE 增益区间下端严格正，并用 full96 实际存储步预测 p=proposed.actual_signed_products[0] 的四分之一进行 Armijo。它必须与 actual_directional_products[0]、armijo_reference_threshold 精确一致且 p>0。使用旧 64 维较小斜率不合格。decision 新增 reference_parameter_dimension=96，原五个布尔键及 accepted 合取不变。

新增参考解析/除法用原 e96_pair_slot.Work 的独立账本（每调用 10 秒、50,000 Fraction、200,000 登记操作、32,768 返回位上限）；observation 在成功/失败 finally 均保存。原实际 endpoint/区间计数不改，也不将参考函数当整数 q+ 的导数。最长 24 个 trial 的该上界独立为 1,200,000 Fraction、4,800,000 登记操作；实际成功值由调用端记账，不声称全部 Python 运算都被该计数覆盖。

## 图与物理预算保持的范围

两块都位于 image_refiner：draft h、x0、xt、p0、pt、actor0、actor1、route/leaf token/MAC 布局必须保持原配对检查。I/TI 图像、feature2、actor2、pit 可以变化。原完整 320 叶物理联合律仍须由实际 endpoint 和保存父核重新验证。MAC 的 I→IT 窄恒等式仍只在这些 upstream 字段逐字相同的门通过后使用，并与全叶期望值交叉核对；不会把效用 tilt 权重用于物理成本。

基线复用依赖已修正 core_revision_02 的完整状态/IO 合同，不能跨运行偷用旧实验缓存。每个 seed 的首个完整新 trial 是唯一 origin，hit 仍重算 cheap、law 与原 CE，十个 witness 每个 trial 仍实际执行。本次冻结词表 24 项都通过字值资格，完整无技术失败的搜索必启动三 seed，因此原 finish 的三 origin 约束可保持；若未来允许某 seed 全部资格拒绝，须另行改为实际启动集合，不能冒用本合同。

本批 runtime 与该 core_revision_02/backtrack_runtime.py 的完整差异见 RUNTIME_DIFF.patch；原基线源码原字节不动。历史 16 试次的逐字等价比较属于 baseline-cache 性能实验，不能要求 mixed96 的新 candidate 与旧64 candidate 相等。本批未来父端应保留同运行 baseline-origin 核验并单独报告新候选实测；不得伪造原历史比较通过。已报告缺失的旧 TRACE 不重建、不触发重跑。

## 明确待接处

三源码本身不是可执行的整体准入：还须完成保存候选消费、k-major/seed 升序 first-feasible 控制、双 member 父核、full96 decision 独立复核、两次参数 copy 的父账、实际费用/原子文件收尾及最终装配。已执行的 mixed96 提取/形成不在此重新执行。原最多24 trial、原科学时限/RAM/输出帽均不自增；Root 独占派发。

所有新增端点结果仍只对应原512训练输入。参考 gamma>0、字值 qualified 及原5门通过是不同命题。实际新训练点可能拒绝，或接受却收益更小；没有全模态、一般递归 NDU、共享参数全局改进或新外部泛化通过的结论。
