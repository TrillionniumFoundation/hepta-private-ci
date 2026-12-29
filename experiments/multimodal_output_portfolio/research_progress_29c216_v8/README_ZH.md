# NDU 多模态输出组合：V8 实际结果与严格比较

本次提交接续研究分支 V7 `8b078127ccd8f9a14ec20ab01a80dd0cafdfbcb8`，保留全部历史阴性结果和失败原件。新增成果是固定有限时域模型的完整实际证据与严格 Stop 差距、与原硬 codec 一致的效用下界资格实验，以及 HIA 仿射表示的正式证明和原生首批实际返回。新两臂 live 训练外层正在独立审阅，尚未作为本版本的训练结果。

## 1. 固定 Poisson 模型的严格结论

原有限时域实际在两个已曝光 development 输入上完成：T=1/4、N=4、4767 对请求/返回、10249 条 typed 记录、48 项保存检查。完整原始 ZIP 的 53 个成员以及正常作业两流已经回读；独立只读审阅保留 146136 个聚合谓词检查。原数值区间与 Static15 重叠的历史结果原字保留。

进一步利用整个 I=[−1/4,1] 上的统一 Lipschitz 界 K=31/16，证明在同一 law、费用和固定控制集合下：

\[
H(S)=-b,\qquad b=\rho S+\kappa S^3>0,
\]
\[
S-U(T)\ge\frac{bT}{1+KT}=\frac{16b}{95}.
\]

两个固定行各做一次精确 Fraction 代入；共两个完整返回、136 项检查，过程 exit0，stdout/stderr 为257/0。没有再求解 QP、风险函数或 ODE。原区间与解析上界的交集如下；表中仅显示舍入值，完整有理数留在原件。

| development 输入 | 同费用立即输出 | 强制继续的最优净效用新区间 | 至少损失 |
| --- | ---: | --- | ---: |
| P18_08 | 0.719107990916 | [0.654254089102, 0.705487696087] | 0.013620294829 |
| P31_06 | 0.973850486423 | [0.898252224283, 0.952621710528] | 0.021228775895 |

这里的严格比较对应新吸收 Poisson 的固定 law、no-Stop 方程和同一共同费用位置。它不自动转移到原 B2/N7 或正在训练的生成状态。方法上的直接要求是：继续动作必须带来状态、信息或生成能力的改善，并足以覆盖延迟、费用与风险；当前固定不利 payoff 的重分配无法在这两行提供该改善。

完整证明和实际：[严格 Stop 差距](../absorbing_poisson_29c216_v1/strict_stop_gap_application_v1/THEORY_ZH.md)、[两行原返回](../absorbing_poisson_29c216_v1/strict_stop_gap_application_v1/actual_v1/RESULT.json)、[根读回](../absorbing_poisson_29c216_v1/strict_stop_gap_root_v1/ROOT_COMPLETE_READBACK.json)。

## 2. 硬输出一致的终端下界

新终端使用既有 memory codec 的实际文字字节范围、图像/音频/视频量化定义和同一 joint quality。文字部分以覆盖全部缺失字节位置的 margin-hinge 上界控制硬错误；数值部分显式包含既有二进制浮点词和量化误差。joint 仍是 sum/8+min/2；hinge、floor、min 或竞争类相等边界不伪造普通导数。

冻结的纯资格实际通过8组、33次请求、25个成功返回、8个预期拒绝与25项保存检查。完整103成员归档及189/0两流已核；Q02“下界上升而硬输出不变”反例也保留。因此后续两臂训练必须同时报告 LOWER 与 HARD 的 BEFORE/AFTER，并独立比较 Joint 与固定 Direct mask15。该资格没有新增模型、encoder、codec 或目标调用。

来源：[理论](../task_consistent_hard_lower_29c216_v1/source_v1/THEORY_ZH.md)、[独立源审](../task_consistent_hard_lower_29c216_v1/source_peer_v1/REVIEW_ZH.md)、[完整实际读回](../task_consistent_hard_lower_29c216_v1/fixed_eight_actual_v1/ROOT_COMPLETE_READBACK.json)。

## 3. HIA 仿射证明障碍已解决

原 mixed 与 split V2 的第五义务 UNKNOWN 全部保留。读取完整失败查询后，新 affine V3 把两个完整仿射值放入同一个末端 select，使源表达式对应机器终态；对 V2 的全部六参数 ABI 输入保持相同 wrapping-u64 总函数。原研究调用域、首批188项 workload、profile、假设和60秒预算都保持。

新官方 Core→确切 ELF 验证五项义务全部达到预期，完整证明耗时约0.149157秒。服务随后用同一已发射机器码作为 baseline 和 candidate，分别实际调用188次，合计376次 native 返回；另有376次有限参考执行。根已逐个核对完整 u64 原词、原期望、显式角色 MAP 和两份正常作业流。未把64位整数经过 JavaScript Number 往返。

第一次 evaluate 请求把原始 Core 误传为 baseline native，服务在准入阶段拒绝；该错误完整保留。更正请求采用官方 scalar-call qualification 已使用的 same-image baseline 方式，得到 `unchanged`。这是一批正确性结果；没有采用生产 slot，也没有性能改善或完整搜索成本收益声明。完整 cost ledger 保留外部成本未知、未归属发现调用等标记。

来源：[表示等价证明](../text_q13_hia_bridge_29c216_v1/affine_terminal_alignment_source_v3/EQUIVALENCE_ZH.md)、[官方完整证明](../text_q13_hia_bridge_29c216_v1/affine_aligned_official_service_v3/NATIVE_EVIDENCE.complete.json)、[首批实际完整读回](../text_q13_hia_bridge_29c216_v1/affine_aligned_official_service_v3/ROOT_COMPLETE_READBACK.json)。求和算子的新表示及完整24 contexts／4512 cases／3760组成边继续单独验收。

## 4. 原目标仍待完成的实质工作

两臂 hard-lower live 训练、完整生成状态的动态控制、真正 IAV 语义增益、独立未曝光 holdout、foundation 规模 encoder/generator/controller 联合训练与生产集成仍需实际证据。此前 N7 的 Joint external CE 0.7092975779241191 低于预先固定的独立 Direct mask15 0.7167445333863063，继续留在台账；Joint NDU 不能与 external CE 混为同一个指标。

资源优先选择中，先前 Colab 返回 `COLAB_RUNTIME_NOT_TASK_OWNED` 且未派发，Kaggle 未通过认证。当前可执行固定输入实验沿已核准 ROG 路线办理资源门；HIA 仍使用正式配置的 x230。所有作业上限仅表示预算，不是持续研究时间。没有创建续研定时任务，也没有声明全部原目标 blocker 已关闭。

## 原件与版本

中央台账升为 v55，保留 v54 冻结候选、v53 原件和全部旧观察前缀，仅追加本轮新证据。V8 提交采用旧研究 head 的精确父版本约束。main 的 native-return 保全修补已另行发布于 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`；本研究提交不声称已整合全部后续 main 或通过整 main CI。

大型完整原始归档使用无损 `.gz` 保存；完整原 bytes/SHA 及 gzip bytes/SHA 留在对应读回文件。`gzip.decompress` 得到原 ZIP/JSON 的逐字内容。重复下载分页和部分解包副本不重复入 Git；原科学返回、失败及完整 archive 成员没有被删改。
