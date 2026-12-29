# 既有 N7 G/R 实际接收与 new7 接线审阅

## 结论和执行边界

原固定四臂 N7 的 G、R 及后续完整来源准入已经实际成功，不能再次启动。此次独立读取了公开小包的全部 23 个原件，并原字复制到 `original_gr/`。三个正常作业的请求、START、终态、完整 stdout/stderr、两个绑定及最终 RESULT 全部相符。仅标准库元数据审计共 155 项通过；没有导入或调用任何候选、模型、codec、native、目标、远端工具或 Git。

此结论限于保存的正常作业和来源证明。G 的 874,957,650 B 大档、R 的完整 typed 图和全部原 payload 由已保存的 R/最终准入实际检查，本代理没有重复打开这些科学大档。不能将这次元数据复核写成又一次全图科学读回。

本次另发现已完成的同起点独立 Direct static15。已立即通知根代理和 Direct 作者停止重复训练；根代理接管其原 normal 与完整来源审查，本报告只保留已公开的小结果和来源身份。它比上一份限定文件名快照晚进入本次可见范围，旧 `repo_audit_direct_n7_existing_snapshot_v1` 原结论不改。

## 1. 三个已完成作业

| 阶段 | 实际 job | 唯一原 key | 完整两流 |
|---|---|---|---:|
| 原 G | `1a2b8cc57d2-49c7-9bc` | `ndu-prospective-n7-generation-runtime-io-recovery-93254713-v3` | 267 / 0 B |
| 原 R | `1a2b8d2092f-49c7-a1f` | `ndu-prospective-n7-readback-runtime-io-recovery-93254713-v3` | 264 / 0 B |
| 完整 G/R 来源准入 | `1a2b8d617b9-49c7-a54` | `ndu-n7-runtime-io-v3-G-R-complete-93254713-v1` | 538 / 0 B |

三者均 `succeeded`、exit 0、complete/durable，未超时、取消或自动重试。START 的 host、argv、cwd、once key 与各原 REQUEST 一致；status/logs job 一致；hex、文本、offset、next_offset、EOF、seen/stored 全部逐项匹配。原 REQUEST 在 `original_gr/normal/`，作为已经完成的历史请求交付，**不作为新的启动提案**。

完整来源 RESULT 为 36,581 B，SHA256 `9b364818f03f23a252d9542d9b004575ff6b2378ce8481843900790af5623045`。最终正常作业 stdout 对此 RESULT 及 2,269 B READBACK_BINDING 的整文件身份均相符。实际 inline `-c` 源码与保全的 `COMPLETE_GR_ADMISSION.py` 完全相同。

实际远端根：

`/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3`

源 MF 为 `d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c`，executor MF 为 `0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed`。原参数 `--published-commit` 的值是 `sha256:` 加源 MF，这是明确的不可变 SHA 来源标记，不能改称 Git commit。

## 2. 已执行计数与仍未执行的计数

G 共 35 个 phase、735 次 named calls：119 次 public 接入，616 次输出生成；28 bundles / 112 payloads。固定四臂为原 baseline mask0、原 shared mask9、原 Direct mask9、预选 shared mask9，重复臂保留。本 G 中 q-step、actor、kernel、native 计数均为 0；它没有使用新联合训练或新 Direct checkpoint。

G 科学 body 的保存实测墙时是 100.86581102688797 s；其外层 EXECUTION 为 107.07258820300922 s，child 为 105.11091171810403 s。R 科学 body 保存墙时为 70.67778282007203 s（以原 PROCESS 为准）。没有将 2,400 s 的正常作业上限写成实测计算成本。

`actual_matrix` 同时携带后续 S 的预定数目，包括 353 named / 30 phases、28 hard reward、24 aggregate CE 和目标读取矩阵。这个字段来自冻结合同，不是 S 已执行的证据。此次可见实际链只有 G/R 与一次只读准入。其 T 不存在断言仅检查该正常作业当时的原 T 输出路径；不能把它当作以后全系统从未发生目标接触的证明。

七个原观察身份仍是 P17 的 4 个视频与 P37 的 3 个视频。保存权重分别 4×1/8、3×1/6，每 participant 质量各 1/2。7 视频不等于 7 个独立 participant，不给总体泛化或完全未暴露的额外声明。

## 3. 原档与 normal 表示层

| 实际原档 | 字节 | SHA256 |
|---|---:|---|
| G science | 874957650 | `ede41ad013c43ca22b71d4e51e06de7e336ba6d60e08e296bd2208a6b3502e97` |
| G control | 2359400 | `515c69f6525463e138508c6d715b2add1ba48945d030b4cf84291f53f82b79b8` |
| R science | 303367 | `ea827bfc7041d04e32dd4ecb6111287daa1e9c22db8f6c3d8f31e2fe03d34452` |
| R control | 2328936 | `1257dc910cf0129bd7b456977a53304e424ccc1dffcb1b582e5c04c862748ecb` |

这些身份在原 stdout、OUTER_RECEIPT、GENERATION/READBACK_BINDING、最终来源证明间一致。原 source-run receipts 声明全成员 SHA/CRC/EOF 通过；最终只读源码实际调用 `generation()`、`readback()` 再准入两层档案及 full payload reader，最终 RESULT 保存其返回。这是继承的实际验收证据，而非本代理再次扫描 875 MB。

公开 normal 文件保留了原 MCP 包装和缩进；远端绑定中的 normal 是该作业用 `save` 保存的规范 JSON 包装。两者字节数/SHA 不同。此次用已保存公开 JSON 值的规定规范编码逐个核对了远端声明身份，8 个均吻合，原始公开文件仍逐字保全。`NORMAL_REPRESENTATION_BRIDGE.json` 明确记录该差异，不假称已经取回远端另外 8 个文件的原始字节。

## 4. 同起点独立 Direct 确已出现

新的外部公开目录：

`/workspace/scratch/93254713cb3c/hepta-private-ci/experiments/multimodal_output_portfolio/supervised_direct_once_20261227_9325`

其原 RESULT/STATUS、SOURCE_FREEZE、独立 reader RESULT 均已读取；本次没有读取 NPZ、目标正文或完整数值大档。公开 README 标识 science job `1a2b8ca3700-49c7-99e` 和 reader v2 `1a2b8d1841a-49c7-a14`，完整 normal 尚由根代理取证，本报告不先记为自己已验。

SOURCE MF `ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155`。保存结果明确同 B2 更新前 NEW11：132,796 B / `4469f828165589704a4ed40ff5434f826e2a2677b06102d5a500fde7b70d4cd8`；固定 mask15 目标，独立 8 个 generator block / 16,120 词，1/16 单步，drive/critic 3 块冻结。新 Direct actuator 为 `ee6bd49d86a8bdc4afcd0d2b44678d0820d1cda443d661fdd7eef1ea6a9c1db8`，已与 new7 score helper 中的常量对应。

保存 after hard static15 CE 为 0.8171203397496236；16 菜单中的最佳静态是诊断 0.8176203161778458（mask11），不是训练目标或可部署的目标侧选择。两个开发样本上的该结果不能替代 N7 未评分 cohort 的结果。保留旧 reader v1 归约差异失败，不能因 v2 成功抹掉原失败。

## 5. new7 joint24 / Direct16 的实际可见状态

已存在五个 G/R 源文件，完整静读后原字快照在 `existing_new7_snapshot/draft/`；来源是外部 `runtime_audit/new7_candidate_draft_v1`。这五个文件声明独立根：

`/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1`

源级 G key 为 `ndu-new7-joint-direct-generation-93254713-v1`，R key 为 `ndu-new7-joint-direct-readback-93254713-v1`。这是**源码声明**，本机限定目录没有相应原 REQUEST/START/STATUS/LOGS，也没有 `REGISTRATION.json`、完整 source MF 或 actual RESULT。不能据此断言远端未启动；后续只有根代理沿这些原名只读对账，不能另造 key 再开一份。

计划 G 为 7×(24 joint +16 Direct)=280 bundles / 1,120 payloads；21 phases / 5,271 named calls，896 q ticks、56 actor、56 kernel，0 encoder、0 native C0、0训练/FD/VJP。每行 Direct 固定 mask15 为主评价，完整 16 菜单只是诊断。joint 保留目标前原始 policy/event words；R 独立恢复全部原图和 1,120 payload，不能用旧 R 的 112 代替。

代码具有实质准入：原 checkpoint/旧 G/R 全来源门；候选 NPZ 和全部 11 数组 pin；原 23 块前后原字；每行 input/policy/event/fees；每逻辑输出 ACK 与封口；完整 cohort 两候选无部分成功；成功正常终态、完整两档、source-after。但待封的注册数据尚不可见，因此这些门还没有实际来源值闭合。

本机还有独立 score helper 五件，完整静读并核三件 MF成员。MF 398 B / `aafa94ee6aa07f2a31286500083c74d4714542e116455c4fb88e2979f9ab6cbd`，`new7_score.py` 22,374 B / `d3f3a0daddc269ee220b0c042ab568eaec7c2f65a91f4e84ea9afffb438b859b`。INSTALL 为 source-only 元数据，未附其独立 normal 原件，此处不把它升级为已完成评分。

它预定 2,596 named scoring calls（不含目标释放）；28 LINEARIZE、0 VJP；1,120 decode / 1,120 visible check，34 次七行 CE 聚合。joint NDU 与 external CE 分报，主横向指标是共同 external CE；Direct 主值固定 static15，native adapter 必须 None。所有行费用 policy 的 source identities 相同，各行实际 copy fee 可以不同。四个 whole-box 检查在此新 helper 中是成功门，失败会保留后拒绝；不能以旧 B2 正常通过推断本门已通过。

## 6. T 前尚未闭合的执行接线

原 `COMPLETE_GR_ADMISSION.py` 中 `T_requires_new_joint_Direct_frozen_code_and_actual_G_R=True` 是报告常量；它没有加载新候选注册或 score MF。旧 `run_n7.py` 的 T 分支确实准入原 G/R，但随后直接调用原 `n7_install.install`。它不认识新 joint24/Direct16 的 1,120 payload 或独立评分源。因此不能把旧 T 的原合同未修改地当成本轮新条件的实现。

已读五个新 G/R 模块明确 **没有 T/S 入口**；score helper 也明确只接收已释放目标，不实施释放。这不是它们越权，但说明目前该本地片不能独自满足根要求的 T 前检查。

`PRE_T_REQUIRED_INTEGRATION.md` 给出复用这些现成模块的确切校验位置和数据连接。该文件是接口审查，不是第二套 producer，也没有假造已批准的 T request。真正 T 入口应在第一个目标正文读取前执行完整既有 `admit(G)` 和 `admit(R)`、交叉核新 closure/registration/score source、固定两候选和共同 cohort/fees/评分语义，并先持久化含实际 pins 的门返回。缺项必须拒绝，不能单凭 `T_barrier_active` 或 publication `true`。

## 7. 阅读范围

本次全文语义阅读：23 个 G/R 小原件；原 T runner 与 contract；new7 五个候选 G/R 模块；score helper 源、协议、依赖、清单、INSTALL；Direct 七个公开小元数据。`SNAPSHOT_INDEX.json` 列逐文件原路径、字节/SHA及本机快照，候选源码只 AST 解析，0 函数调用。

另 13 项保存来源连接检查通过：score helper 的十依赖 pin 与原 N7 全 MF 对应，Direct actuator/base/kernel 常量与实际保存 RESULT 对应。第一次辅助元数据脚本错误地试图用 `ast.literal_eval` 读取含移位表达式的 STAGES，随后因不存在该解析结果而 KeyError；完整工具输出保留为 `SOURCE_LINK_V1_ERROR.tool-result.json`。删除这条无关的输出语句后独立 V2 仅完成上述 13 项元数据比较，没有修改候选、门限、原结果或重跑科学。155 项正常链检查与这 13 项来源比较分账。

没有全盘搜索私有材料，没有打开 F32/NPZ/media/target、没有实际重新执行 G/R/评分/归档 reader。Direct完整来源审查由根/理论代理继续。新7完整注册、部署和 actual 正常链的缺失仅针对本次允许范围的本地可见材料，不代表对远端状态作负面事实断言。
