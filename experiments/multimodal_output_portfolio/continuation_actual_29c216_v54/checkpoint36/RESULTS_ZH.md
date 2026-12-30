# Checkpoint 36：四模态分配实际结果、保存证据和后继源码

本检查点保存一项已完成的有限分配实验及其独立读回，并汇集固定版本的源码审阅、数学推导和后继执行包。**原分配结果仍是 8 个案例中的 5 项达标、3 项 HOLD；语音初态的 8 项 weak 失败也全部保留。** 新的保存点上界消费者、340-bit law 载体与最小 HIA 核的源码，不因进入发布清单而获得实际运行资格。

研究分支的本次拟议父提交为 `29709b557add46ddf1f53e50ede5eb11bd340134`，父树为 `b8edfd5b09990a99410969eb035eeedcbbaeffb1`。发布前缀固定为 `experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint36/`。这些是发布基线；main 审计的独立截止点另列于第 1 节。所有 tree、commit 和 ref 操作由根代理完成，本准备过程没有更新任何 ref。

## 状态总表

| 证据组 | 本次实际保存的事实 | 不包含的资格 |
|---|---|---|
| 固定 main 增量审阅 | 完整路径清单、172 个 readset 版本的原字和明确语义审阅范围；15 个既有不可变交付对象 | 全仓库所有正文均已语义审核；后续 main 提交的审阅 |
| 四模态 allocation | producer 和独立 saved checker 均实际成功；333 个原点、324 次更新、40,147 项保存检查；5 达标、3 HOLD | 8 项全部达标；共享 W 全局最优；普通 hard-codec J 改善 |
| 动态 allocation 桥 | 三份理论原稿及明确范围的独立同行意见 | 连续极限实际收敛、线上控制或新训练结果 |
| 保存点上界收紧 | 原理论、数学同行审阅和独立消费者完整冻结源码 | 新消费者实际结果；将原 HOLD 追认为成功 |
| 340-bit 四模态 law | 原数学/参考源不变的 host 载体、独立保存矩消费者及完整交付 | 本组中的 functional / saved actual；Colab 分配成功 |
| 最小 HIA 四核 | 固定 ISA 来源、四个最小 scalar 核、有限工作负载与独立源码同行 | 本检查点中的 native actual；完整权重生成核、真实随机源资格或加速 |
| speech 初态弱信号 | 全部公开原件、299 项保存标量核对、16 个端点连接；8 项原 weak 保留 | 新标量消费者实际、完整私有 Tensor 核验、训练改善 |

表中“保存检查”是对既有原件和关系的实际消费，不是重做原科学计算；“源码”与“实际”在清单和目录中分别列出。[完整状态快照](publication/SNAPSHOT_SCOPE.json)给出机器可读边界。

## 1. main 增量：固定截止点和正文范围

审阅从 `0994c51b266e705eb1a9a6b07e2168c19358c9ea` 到 `2b59076f64d65e5068fddbbae5590b07c517368f`，截止树为 `0cae8d561bf82e9992aacc60437ac07bdaa19082`。完整仓库路径清单与指定正文 readset 分开保存：172 个 readset 版本共 4,107,999 字节，55 个 Python AST。**完整路径索引不等于所有正文已语义审过**；后续 main 变化也不在这一截止点之内。

原审阅报告、allocation 误差桥、依赖图、缺口清单、readset、清单与运输脚本均保持作者冻结原字。15 个已上传对象直接复用，其完整 Git 工具回执一并保全；另保留最终交接和控制对象的原始回执。16,325,667 字节、646 成员的完整审计 ZIP 继续由原来两个连续分片承载，没有把未上传的整 ZIP SHA 当作已上传对象。

入口：[审阅报告](main_integration/REVIEW_ZH.md)、[allocation 误差桥](main_integration/ALLOCATION_ERROR_BRIDGE_ZH.md)、[最终交接](main_integration/delivery/FINAL_HANDOFF.json)、[原分片计划](main_integration/delivery/TRANSPORT_PLAN.json)、[语义 readset](main_integration/SEMANTIC_READSET.json)。本检查点只核这些保存对象的完整字节和对应关系，不新增项目或科学执行。

## 2. 四模态 allocation：完整实际及原 HOLD

数学源身份是 `3dd6aca0d67a10204e8ee3c2dc7c5b2b218785dd0325964cdcb93a8b622909cf`；ROG 有界载体身份是 `b70b577a86dcc17165a1fa5ddf34d1506adf40f69f4063626dc927224f80b142`。两者保持独立，载体实际没有被称为 Colab 资格。

| 项目 | Producer | 独立 saved checker |
|---|---|---|
| 实际 job | `1a2c4de6647-49c7-1c5c5` | `1a2c4e3461f-49c7-1c674` |
| receipt elapsed_seconds | 1.2917267510056263 | 0.37165925500448793 |
| 完整 ZIP 字节 | 1,246,691 | 298,063 |
| 完整 ZIP 成员 | 52 | 48 |
| ZIP SHA-256 | `b1d3efa5a11303619ebf9ab9215abf5166e28243d6f8aac3c5c739c4a5ea6a3e` | `73f4144874f77dea031414760ad5ee348c45df570c2612abfc2889f2b86088f8` |

上述时间是各自保存 receipt 的 elapsed 字段，不是排他的数学耗时，也不是硬件速度比较。原 normal、输入、source before/after、stdout/stderr、运输分片、工具原文、归档与根准入全部进入完整包。两个 ZIP 都已经完整下载，逐成员 SHA、CRC 和 EOF 已核；本发布准备再次读取其完整字节，不重跑优化或 checker。[根实际准入](allocation/ROOT_COMPLETE_ADMISSION.json)、[producer receipt](allocation/PRODUCER_RECEIPT.original.json)、[saved receipt](allocation/SAVED_RECEIPT.original.json)可直接阅读。

原结果共有 8 个案例、333 个保存点、324 次更新，独立 checker 检查 40,147 项关系，新增 solver 点数与平方根求解为零。原 5 项 `CONDITIONAL_GAP_CERTIFIED` 和以下 3 项 `BUDGET_HOLD` 原样保留：

- `full_support_risk_interior`
- `max_affine_nonsmooth`
- `beta_zero_strong_cost`

这些标签属于各自固定 law、critic、费用和可行域下的四维 conditional allocation 问题。producer 进程成功表示按合同完成并保存退出状态，不表示所有案例均达到目标，也不证明共享 encoder/W 或完整 NDU 目标的全局最优。

完整载体 source、delivery 与实际执行目录合并为一个确定性 ZIP；它的每个选中成员均有长度、SHA-256 和原相对路径。发布时按连续 450 KiB 分片承载，最后一片可更短。[完整索引](allocation/complete/ALLOCATION_COMPLETE_INDEX.json)列出全部偏移和成员；恢复方法见第 8 节。原两份 actual ZIP 作为该包的原成员保留，未重新封装成替代 actual。

## 3. 动态 allocation 桥：有限误差与连续时间尺度

[主稿](dynamic_allocation/THEORY_ZH.md)、[先前工作和可测性补充](dynamic_allocation/PRIOR_ART_AND_MEASURABILITY_ADDENDUM_ZH.md)、[连续尺度补充](dynamic_allocation/CONTINUUM_ERROR_SCALING_ADDENDUM_ZH.md)完整保留。独立同行阅读范围是原主稿与第一份补充；连续尺度补充落实同行指出的条件，不能倒写为同行已审过三份全部原文。[来源清单](dynamic_allocation/MANIFEST.json)与[同行报告](dynamic_allocation/peer/PEER_REVIEW_ZH.md)明确这一范围。

理论结论是附带明确条件的残差传播、有限 fuel 下的全局值界和按时间尺度归一后的局部一致性。固定物理时域细化时，仅有未归一单步残差趋零不自动足够；需要相应的 `o(Δt)` 条件，或 vanishing normalized Hamiltonian gap 加上正确的离散误差尺度。有限控制问题的这些结论不能替代全参数共享 W 的全局优化证明。本组没有新增连续极限或模型实验。

## 4. 保存点上界收紧：新推导与未运行消费者

[根理论](gap_tightening/THEORY_ZH.md)和[独立数学同行](gap_tightening/peer/REVIEW_ZH.md)保持原字。对同一强凹问题，若全域强凹常数下界 `μ>0`，保存的值上端为 `u`，同一个合法超梯度的逐坐标误差满足 `||g−ĝ||∞≤e`，则在四维单纯形切空间上有

\[
H^*\le u+\frac{\|P\widehat g\|_2^2}{2\mu}+2e,
\qquad P=I-\tfrac14\mathbf1\mathbf1^\top.
\]

`2e` 来自两个单纯形点间的 L1 距离至多为 2。该界可用于合法的非光滑超梯度与边界点，`μ=0` 时跳过，不能除零。结构上界则依赖完整对称矩阵的 Loewner 条件 `B≼0,C≽0,Q≽0`；对每个原费用平面 j，

\[
H^*\le k-b_j+\max_i(r_i-d_i-a_{ji}).
\]

新消费者源码身份为 `23e9c2c08db45120720d7dad2e4f202d21e3cc7863f552087c78e83036497206`。它仅消费完整既有 producer/saved 两 ZIP、原 actual normal/source/control 与全部保存点；用有限 Fraction 算术将旧 upper 与全部合法新 upper 取最小，保持原 lower、最佳点、target 和退出标签原字，另输出新界及来源。它不导入原 solver/core/checker，不生成新 α、梯度或平方根；负 gap 要报错，不能截成零。

此包只给出完整待审源码、安装器、normal 和 false/null 模板。根已另行安排代码同行及实际准入，本检查点**没有**新消费者实际结果，未填写三项 HOLD 的后继判定。[源码 ZIP](gap_tightening/consumer_source/SOURCE_ORIGINALS.zip)、[入口](gap_tightening/consumer_source/RUN_TIGHTEN.py)、[资源合同](gap_tightening/consumer_source/RESOURCE_CONTRACT.json)、[交接](gap_tightening/consumer_source/HANDOFF.json)保留审阅和执行边界。

## 5. 340-bit 四模态 law：完整冻结载体

[source](law340/SOURCE_ORIGINALS.zip)与[delivery](law340/DELIVERY_ORIGINALS.zip)完整保存，载体 MF 为 `6a0ece85ba94d6a314512cbbc8641007e87512938afb4b228f0e16ddde31e9cf`。原 340-bit 数学和 checker 未被 host 包改写。固定 functional 矩阵为 114 个输入，保存 16 个权重、64 个概率导数和 15 个六 limb CDF 阈值，另有预定边界和负控制。这里列的是冻结合同，不是本组新增 actual 计数。

独立保存消费者按中心乘积矩及其导数关系核验原权重、导数和分类边界，不重新计算原 16 项概率多项式或有限差分。[保存矩证明](law340/SAVED_MOMENT_PROOF_ZH.md)给出唯一性条件；[README](law340/README_ZH.md)和[HANDOFF](law340/HANDOFF.json)给出完整执行边界。functional 120 秒、outer 180+60/240 秒、单 CPU/AS256MiB 等原限制保持。

本组仅保存冻结 source/delivery，不纳入仍在协调中的 runtime 或账户状态，不把“账户曾 ready”当成分配成功，也不借用其他任务的 runtime。root 后续若采用云优先的独立载体，其实际请求、生命周期和保存来源须另行入账。

## 6. HIA 最小四核：scalar 原生资格的准备范围

源 MF 为 `5ba56035ce91d71b7afc32e327e77dea1e6db73108cd6c520dad3594a2df00de`。固定来源是 Hepta `632c7a928a762b2de842fed56f4d658ad07ff675`、hepta-runtime `28bcc3cf2a51cd0614c21a414a2e81b784299f82`，目录与 ISA 原件完整留存。四个最小核及冻结有限工作负载如下：

| 最小核 | Core 操作数 | 预定案例数 | 限定功能 |
|---|---:|---:|---|
| `grid56_decode` | 25 | 17 | 合法 F64 概率原词转精确 56-bit 网格整数 |
| `mask_top` | 4 | 6 | 高 limb 的固定低位掩码 |
| `compare128_fold` | 8 | 8 | 无符号双 limb 比较及状态折叠 |
| `cdf_rank_step` | 4 | 6 | 精确整数 CDF 分类的一个比较更新步 |

四核合计 37 个预定案例。包中另有可选 helper 源，但最小同行结论只覆盖声明的四核及其限定组合，不将可选源码或过去其他 57-op 核的资格挪用到本轮。每核保留 64-op、6-word、scalar 零效果边界；buffer profile 与 scalar refinement 不混同。

[完整源码](hia_minimum/SOURCE_ORIGINALS.zip)、[上游原件](hia_minimum/UPSTREAM_AUDIT_ORIGINALS.zip)、[主动源码视图](hia_minimum/ACTIVE_SOURCE_VIEW.txt)、[同行报告](hia_minimum/peer/REVIEW_ZH.md)完整保留。本检查点不抓取正在变化的 actual 目录，native admission/执行结果由根在后继封包中单独保存。

完整多 limb 权重生成多项式尚未变成已资格化的原生内核；外部 Python 整数参考不能称为 native。真正均匀、独立的随机输入仍是独立假设/接口义务；有限边界样例不证明随机频率。也没有从源审或原自比较 `unchanged` 推出速度提升、全语言证明或浮点算子资格。

## 7. speech：保留弱信号，不用新的源码消除旧失败

speech 包固定于同一 main 审计截止 `2b59076f64d65e5068fddbbae5590b07c517368f`。全部 136 件公开原字共 6,115,670 字节已保存；299 项旧保存标量/门/范数比关系及 16 个 complete 端点连接已经核对。公开字节覆盖和全文语义 readset 分开列明，没有把 136 文件搬运说成全部语义审核。

原 8 项语音终端检查仍是 `WEAK_SIGNAL_UNRESOLVED`，`scientific_passed=false`。它们来自固定四个训练样本上的两模式、两方向、两步长；不是八个独立语料样本。八项 `|U+−U−|` 都低于原 `8e−12` 分辨率门。四项 bias 的 numerical agreement 为真仍不足以通过分辨率门，四项 weight 也不能借其他通过项获得资格。

原件支持“初态支路不是零梯度；长递推和方向投影仍需分开调查”的有限定位，没有发现足以归咎于错误接线的确定缺陷。保存范数比不是 Jacobian 算子范数、统计显著性或全网络机器梯度证明。原逐帧 rate/stack-seed 不完整时，不能把未保存的因果分解补成事实。

新四个诊断模块只做静读/AST，尚未运行。完整 53 件私有语音 Tensor 合计 65,648,546 字节没有在本公开副本中取得，最小 14 件集合为 18,313,412 字节；历史 descriptor 不证明当前正文存在。新标量包围即使将来收紧，也不自动覆盖生成 continuation 的网络舍入误差，更不改变旧 gate。

入口：[审阅报告](speech/REVIEW_ZH.md)、[理论](speech/THEORY_ZH.md)、[后继资格设计](speech/QUALIFICATION_DESIGN_ZH.md)、[完整 source/原件 ZIP](speech/delivery/SOURCE_ORIGINALS.zip)、[原 weak 文件索引](speech/WEAK_ORIGINALS.json)。完整 ZIP 含原 speech 汇总、两模式资格 JSON、原记录和工具回执；无删改失败、降阈值或新训练结果。

## 8. 完整性、恢复与发布边界

`publication/COMPLETE_COVERAGE.json` 列出本次选中的每个物理文件及完整字节表示：直接发布文件、原冻结 ZIP 的成员，或补充/分片 ZIP 的成员。`publication/REUSED_BLOB_PROOFS.json` 将复用 Git SHA 与完整原工具回执连接；只计算得到的 SHA 不会冒充已上传对象。`publication/ZIP_MEMBER_READBACK.json` 保留全部选中 ZIP 的 CRC/EOF 与成员 pin，`publication/FROZEN_MANIFEST_CHECKS.json` 保留冻结源码清单核对。

allocation 完整包恢复时，下载索引与全部 `.partNNN` 到同一目录，再以 `publication/REASSEMBLE_COMPLETE.py <index> <不存在的新ZIP路径>` 校验连续偏移、每片和整档 SHA、全部成员 CRC/SHA 后 create-only 写出。该脚本只处理保存字节，未执行 allocation 代码。其他已有 ZIP 保持原字；supplemental ZIP 只承载未被这些原档或直接条目覆盖的交付/回执文件，完整逻辑路径仍可恢复。

本准备工作执行的仅是本地元数据、字节读取、SHA/CRC/EOF、确定性封包与清单生成；没有调用新的科学函数、原 checker、H、模型、native 或云任务，没有 tree/commit/ref 写入。当前 actual 仅限表中已保存且已准入的原实验。发布前由根核对 `UPLOAD_PLAN.json` 的固定父提交与当前研究分支，采用适当的非强制 lease 更新；不得将准备计划当成已经发布成功。
