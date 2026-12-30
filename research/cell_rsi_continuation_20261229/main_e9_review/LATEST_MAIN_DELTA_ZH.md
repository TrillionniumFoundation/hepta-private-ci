# 最后固定主线增量：8de88 → e9fb5b16

本次只通过 GitHub connector 读取一次 `main`，固定为 `e9fb5b16b354617b108cb58326dc6c5fa9101d3c`，未继续刷新。基线为 `8de88fd39f823b7707b6906dbe7892b8855b20dd`；GitHub compare 为 ahead 15、behind 0、共 15 个提交、90 个新增路径。全部路径位于 `research/`：NDU continuation 55 件，WSP checkpoint 35 件。没有生产源码、CI 或既有契约文件变更。

[固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8de88fd39f823b7707b6906dbe7892b8855b20dd...e9fb5b16b354617b108cb58326dc6c5fa9101d3c)。`CHANGESET.json` 完整枚举全部 90 路径及 15 提交、父提交和原始 UTC 时间；并非只记录下面的摘要。根代理另行负责本地完整差异、合并及发布。

## 对当前结论有影响的新内容

| 增量 | 新增结论或候选 | 证据及适用边界 |
| --- | --- | --- |
| 实际 HCSN sigmoid/tanh 解码器凸域 | 固定隐藏状态、目标、mask、概率和费用后，仅编辑最后仿射层；sigmoid+MSE 的最大目标无关逐点凸域为 `|z|≤log 2`，tanh+MSE 为 `|z|≤(log 2)/2`。与合法紧凸预算/保护集合相交且非空时，可构造原损失的凸优化子问题。 | 对应真实 128→64→784/4096 decoder。没有检查父 checkpoint 属于该域，也没有求解、编辑或质量实验；只有父参数也可行时，理论最优值才可与父值作不劣比较。不是一般非线性网络凸性、SOCP 闭式解或生产采用。[W1] |
| 条件矩误差与尖锐区间 | 给出支持约束下均值/二阶矩误差、精确可行矩交集及尖锐风险界；区分粗 cell 条件 law 与完整输入条件 law。 | 同一 capture 的未来帧保持配对；固定评分族、独立且同目标条件矩的校准样本是前提。21 条训练 capture 参与 decoder 训练，不能据此回填独立置信区间；当前自然输入的逐输入误差界仍未知。[N1][N2] |
| 交付时序与延迟费用 | 只奖励终端质量且内部无新观察时，递归费用折减可使晚付同一笔费用严格改善模型目标；给出受限最晚时序及使单次延后不利的延迟罚充分条件。 | 不把旧十个 front-loaded 计划最优扩大为所有调度最优；不是实际质量、延迟或墙钟加速。运行中奖励、期限、资源冲突变化时须另建状态和协议。[N3] |
| 保留时间结构的上下文候选 | 原逐时刻 `E_t` 加零初始化持久残差 `C`，在实数模型和相同初态下保留初始内容函数及原参数梯度；旧 C-only 结构清零不具有该恒等性。 | 新源码候选尚未执行。额外 MAC、E/C 内存、head 和后继状态费用继续存在；内容恒等不等于收费 NDU 恒等，也没有 F32/生产恢复资格。[N4] |
| 版本化联合更新条件 | 在共同可行目录上，更新旧计划的完整经验增益 G 与旧选择误差 ε 给出 `Vhat(new)−Vhat(old)≥G−ε`；真实值还须扣除两代统一模型误差。 | 新权重须真实重算 paired outputs、moments、费用和新世代绑定；旧 bank 不能换 SHA 冒充新执行。尚无把训练、完整新 bank 和重新规划接成同一实验的新增实测。[N5] |
| HCSN 不变域与 NDU 状态 | 针对固定源的单层 input-conditioned Erlang 动力学，给出 `[0,1]^2` 不变域及相同驱动下 `exp(−Δ/2)` 收缩；固定输入/权重/动作时内部状态更新为确定映射。 | 不能推广为多层、变参数、反馈控制下共同收缩；终端未知未来的风险与确定内部步骤分开。仍需实际浮点误差、生产状态和跨模型状态合同。[N6] |

上述数学主稿和候选均为 SOURCE_ONLY，新增模型、训练、求解器及原生科学执行为 0。WSP 的另一个新增部分是**已经执行的历史回执交付投影**：20 份原回执变成独立投影，16 份 JSON 的 17 个 nonce 字段及 4 份旧 RPC envelope 按声明转换，原科学原件保持。其 `RESULT.json` 明确标为 `PASS_DELIVERY_PROJECTION_ONLY`；这不是新科学实验。无 future-import 的 replay 源只做静态对应，没有执行。[W2]

## 两个必须保留的时点/数学边界

1. 新发表的原仓架构审计固定于 `82655405824dbd8bd56d55fd86ae0d11ae35d849`，报告 30,311 路径、61 份人工全文或相关区段及 12 个剩余问题。这是旧固定源的 SOURCE_ONLY 审计，不是 e9fb 全仓重新执行。其 direct-stem 旧 pin 不匹配不能替代本轮发布分支已做的显式 consumer profile 修订与实际构造/旧 checkpoint 拒绝证据；也不能将两份审计的路径数混算。
2. 新 HCSN 文稿第 3 节的四阶余项界是把 `1/6` 视为精确有理常量的 Taylor 截断界，原稿也排除了 IEEE 舍入。若用于本轮“实际 binary64 字面值的源码实数图”口径，仍须保留已有勘误中的 `ε6 x²`，其中 `ε6=1/108086391056891904`；逐步 Torch 舍入再另计。不要用新稿覆盖本轮更细的误差身份区分，也不需要为此重写其冻结原文或重跑模型。

## 身份核验和本次操作范围

`READBACK.json` 保存固定 SHA 下回读的 30 份主要文稿、元数据与六份 decoder 原依赖。`SOURCE_IDENTITIES.json` 独立计算这些文本的 UTF-8 字节数、SHA-256 和 Git blob SHA：30/30 与 connector 返回 blob 相同；另有 32 项发布/原冻结/独立审阅身份匹配，包括 16 件发布清单条目、六份实际 decoder 依赖、其原冻结清单及六条执行路径绑定。HCSN 源 `model.py` 仍为 13,012 B、SHA-256 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。

完整路径枚举不表示对 90 份文件逐行语义审查；本次人工重点是上表主要推导、候选机制及身份限制。没有导入候选、读取权重/媒体、运行模型/数值测试、执行 Git fetch/merge 或修改任何上游文件。所有新主线内容与本轮 fixed12、finite17、actual15、budget21 分开记录；没有新增计入这些组的通过数，也不支持将剩余 RSI blocker 全部标为闭合。

## 固定来源

[N1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/ndu_portfolio_continuation_20261229/conditional_moment_error_v1/MOMENT_ERROR_AND_CAPTURE_SAMPLING_V1_ZH.md
[N2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/ndu_portfolio_continuation_20261229/conditional_sharp_moment_bounds_v2/SHARP_MOMENT_BOUNDS_AND_POINTWISE_SCOPE_V2.md
[N3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/ndu_portfolio_continuation_20261229/conditional_delivery_timing_v2/DELIVERY_TIMING_AND_LATENCY_V2_ZH.md
[N4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/ndu_portfolio_continuation_20261229/structured_context_identity_v1/METHOD_AND_IDENTITY_V1_ZH.md
[N5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/ndu_portfolio_continuation_20261229/joint_training_portfolio_update_v2/THEORY_AND_VERSIONED_UPDATE_V2_ZH.md
[N6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/ndu_portfolio_continuation_20261229/hcsn_invariant_ndu_state_v1/HCSN_INVARIANT_AND_NDU_STATE_V1_ZH.md
[W1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md
[W2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9fb5b16b354617b108cb58326dc6c5fa9101d3c/research/wsp_checkpoint_bridge_20261229_c072/DELIVERY_PROJECTIONS_ROOT_REVIEW_ZH.md
