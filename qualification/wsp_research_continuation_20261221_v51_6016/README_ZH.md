# V51：精确权重逆像实测与全局价值规划推导

本轮完成真实保存世界的单 Q 权重舍入逆像实验，推进完整策略分区、共同价值约化和全 147 坐标共享逆推。实际运行、源码阶段与下一步准备分别列明，原模型负结果完整保留。

## 1. 单 Q 逆像已经实际完成

固定 old33_08_train_07 的原 H48、合法动作、转移律与 R3 floor，在 literal sequential RNE64 读出电路上处理 Q56。32 个预给期望的边界向量通过；294 个原 Q 数字到 RN64 的绑定及 294 次整数 F32 提升完成。充分动作内集 inner403 与必要动作外集 outer406 各独立处理全部 319 行。

**两臂均保留原 4,339 字全域**：rank `[1134692051,1134696389]`，F32 字 `bbddf92c` 到 `bbdde83a`。单状态无空区间，交集没有收紧。这解决该固定世界及固定读出语义的逆像计算问题；其余 176 世界和端到端收益仍按原评价记录。

| 实际臂 | 状态 / 动作成员 | 固定 Q dot | 可变读出逆推 | API take | worker CPU 秒 |
|---|---:|---:|---:|---:|---:|
| inner403 | 319 / 403 | 638 | 50 | 347,344 | 1.394041444 |
| outer406 | 319 / 406 | 638 | 49 | 346,654 | 1.415393637 |

完整目标 API 为 694,392 次，含边界向量及输入绑定。worker CPU 3.496260573 秒；独立子进程 wait4 CPU 3.563972 秒、wall 3.581940683 秒。native、Actor、body/Belief forward、DP、BFS、训练及参数查询为 0；软件逐位算术和固定读出仍计入真实成本。没有据此给出相对 native 或训练的速度优势。

完整 99 成员包与 98 个载荷均经过逐字核验。结果和实现已推至 [hepta-runtime f94e0e7](https://github.com/TrillionniumFoundation/hepta-runtime/commit/f94e0e725a1ac692e7295e216b5b8330424a50cf)，目录 `experiments/weight/hia_q56_exact_rounding_preimages_20261221_v1/`。本目录的 `exact_preimage_actual/` 保存报告、实际结果和源码索引。完整私有实际包为 2,533,321 字节，SHA `f4104d54788a14626e11c334b793dc4a4cd20e8012bf9e657d150a3c6bc154b7`，Library `libfile_fde3_f-3013148502d88191a3167cae228ff3a4_8da960a3c0b48191a74898256d846263`。

### 模型身份纠正

原 catalogue 的 `native_final` 是 R1 `fcfcab25…`，当前逆像模型是 e6 `e6e85fcf…`。state23 的 R1 动作为 2；e6 动作为 1，安全集为 `[1]`。本轮依据原 action 文件及 catalogue 来源纠正对应关系，没有删除旧负例、修改原结果或重跑实验。软件顺序 Q1 与原 NumPy 保存 Q1 存在字差，独立 native 对照仍单独验证。

## 2. 从安全区间进入 NDU 价值规划

`policy_gap/POLICY_PARTITION_AND_GAP_REDUCTION_SOURCE_ONLY.md` 给出两项新推导，配套两个 helper 和两轮独立静审。

第一，固定单 Q 坐标时每个状态至多切换一次，因此 319 状态最多有 320 个完整策略区间。分区必须包括安全动作之间的切换；只找安全集边界不足以求 NDU 最优。在转移律、资源项、不确定性项和其他控制量固定，平方编辑代价系数非负时，每个区间的最佳权重字可由距离原值最近原则选出，再遍历全部区间取得这条固定权重轴上的全局最优。结论不扩展为全参数全局最优，也不忽略构造与验证成本。

第二，inner403 与 outer406 的差集只在状态 24、33、37 的动作 1。对于当前有限 DAG，其他状态原 floor advantage 非负时，可以消去其他状态，将全部 638 个价值 floor 条件约化为两 law 各三个 gap 的符号，再重建完整值和残差。循环情形还需完整候选有限值及相应子块条件，不能直接沿用三角求解。

两份 helper 目前为 SOURCE_ONLY。640 次基本 value pass 的界不含额外消元、残差、独立对照或完整动作向量复制成本；本轮没有运行这些 helper 的科学实验。

## 3. 一般 F32 与全 147 共享逆推

`qualification/wsp_shared147_rounding_source_20261221_6016/` 保存共享前后缀、精确舍入、一般 F32 直接投影、规划接口及独立静审。一个状态内复用原 3×48 乘积、前缀和后缀逆像，减少逐坐标重复工作。投影用整数比较、binade 定位及固定宽商余数处理严格/非严格界、正负数、normal、subnormal 和零。

这部分仍是源码结果。实际 147 家族的 provenance binder 保留未实现 stub；不能用合成输入绕开它。先做手工给定期望的 16 组一般 F32 边界、3 个共享小构造及接口拒绝检查，再进入原 147 家族绑定。环境迁移没有触发这些科学实验。

## 4. Colab 真实失败与原生对照

原生区间研究按 HeptaRuntime 正常 plan/execute 提交 Colab，在私有输入首个 1 MiB `archive_put` 抛出 `requests.exceptions.ConnectionError`；随后读取尚不存在的 status.json 失败。全部 36 条阶段记录、17 对闭合调用、原 payload、注册源码和原 controller 终态已保存。

源绑定控制流表明，准备阶段只创建 staging claim，上传异常跳过唯一的 science_wrapper_execute。因此该次科学 wrapper / child 调用为 0，而非仅凭没有输出作判断。**业务状态仍为 UNKNOWN / RECONCILIATION_REQUIRED**；云 quiescence 未证，普通 release 被原门拒绝，未改写原状态。完整 59 成员失败包在 Library `libfile_fde3_f-36587e7956ec81918127860554c00e4b_8da960a3c0b48191a74898256d846263`。

当前适配器已经使用正式 Jupyter chunk 上传。814 字节既有 probe 与 1,174,499 字节主 archive 的结果差异不足以证明根因是大小。新的只读工程设计只补阶段与有界错误信息，没有改变块长、路由和重试。追加 stage-inspect 的未归档本地原件在环境替换后未恢复，不能算入已保全的 59 成员包，也不重新探测来冒充过去的原件。

独立本地 native 对照正在用相同科学输入和至多 28 个独特 query 准备新封套，原云科学 0 明确入账；新执行仍待 source review。原云 key 与释放限制保持原样。

## 5. 最新方法与 CoreWSP 官方输入

本轮继续核验 [CoreWSP](https://arxiv.org/abs/2612.01168)、[Bench the Weights](https://arxiv.org/abs/2611.37936)、[NeuralOS](https://arxiv.org/abs/2612.11933) 的论文及官方发布。CoreWSP 的同结构梯度比较是作者报告；Bench the Weights 的人为缺陷恢复不等价于提高未破坏模型；NeuralOS 的有状态后继编辑说明，撤回早期编辑需要前缀重放，不能只减去旧 delta。

CoreWSP 官方 commit `996acb066e45753a0e597afefd0709a8b194ee98` 的 25 个源码/网络文件已取得并核对 Git blob。官方小 fixture archive 102,006 字节、SHA `2517f7035e06ee6b42f914e48fb37c38ccfe469e51699c1bd7f47e5ead531e2a`，12 个成员共 149,812 字节，涵盖三个开发任务。完整原输入包已在 Library `libfile_fde3_f-bcdb52b54620819189c8b17121a15ede_8da960a3c0b48191a74898256d846263`，458,207 字节、SHA `8bd2e9086472fb0f802d4600892a4ed8bfcf47890ca972c3a0a4a60565e670bb`。

接续复现锁定每任务五折重建与一次全开发集构建，共 18 次 build。当前未把作者 summary 当作我们的结果；依赖、执行封套和环境绑定正在准备。三个任务也不替代作者完整 30 任务、Agent 构造成本或公平梯度基线。

## 6. Pocket4 与研究边界

05:20 的三份新完整只读文件显示 WAITING_FOR_NEW_MATURE_LABELS，114 completed、2 failed、0 running/admitted，成熟标签 0；资源 blockers 当前为空。采集进程存在，但当前新 segment 18 次 socket 失败、0 quote。详见 `Pocket4_Current_Readonly_Refresh_ZH.md` 及 `pocket4/PUBLIC_SUMMARY.json`。生产权重、服务和订单没有更改。

e6 全 177 世界原评价的负例保留：IID64 两 law 有 6/5 个负根，全范围 446/440 个负状态。e6、R1、Adam 构造预算不同，尚无公平总成本优势结论。状态表示、First-Passage/Reset、Call/Put、Belief、全局 NDU 跨任务收益仍需各自因果实证；Fresh6 未读。

真实 MCP 已完成态重入及正常 EOF 保持已证范围。拟进行的真实 crash 恢复分支受到自动安全审查拒绝后已停止；只读现有日志不能当作实际 crash 测试。live integer/bool profile 不因研究 F64 owner 通过就自动升级。

执行环境替换后，本轮从 Library、GitHub 和原工具响应恢复了已归档结果、证明、源码及 CoreWSP 输入，均按原 SHA 核验；未重跑完成实验。新工作卷曾 ENOSPC，现使用独立临时目录并及时保全。未归档且不能恢复的文件按缺失记录，没有编造完整性。
