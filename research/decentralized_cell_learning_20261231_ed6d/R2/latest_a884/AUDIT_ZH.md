# 固定 a884f135 的研究与生产增量复核

## 范围与结论

本次只读复核固定主线 **a884f135ec66e39cb191aa7ca4790d348af0cab0**，根 tree **d37076842e5c1b5d1f2634cc5b244554e26c2041**；比较基线 **03a87690ba42eeaea82d5db907806a641bb57f43**。83 个提交主要交付研究原件。完整目录为 **44,500 blobs、7,414 子 tree 路径、6,695 唯一 tree 对象、1,082,859,020 逻辑 blob 字节**；958 个 blob 路径变化。唯一生产源码变化是 compaction_checkpoint_host.rs 两处等价的 PoisonError::into_inner 方法引用。

Git compare 的前 300 文件没有被当成完整集合。本次复用旧完整清单，读取 13 份未截断 tree 响应，按 Git 原二进制 tree 编码重算全部 **7,415 个 tree 路径（含根）**，零不匹配。全清单 SHA-256：4455cc3ccb801c887967344f5958be9eeda4570350190aaab2d66b7019b99868。该结果证明目录和 blob 身份覆盖，**不等于全仓逐行语义审计**。语义范围限 SOURCE_INDEX.json 的 47 份固定原件；大型历史 JSON 只审计下述字段及来源链。本审计新增科学、模型前向、训练、Rust 测试及 ref 修改均为 **0**。

## RSI：有条件的接受定理与 46 项算术控制，未证明无限自改进

rsi_acceptance_r0 在当轮前冻结候选、父模型、估计目标、样本量、比较数与完整成本；统计单位须为条件独立的新完整任务或学习过程。配对比较可共享同一单位，重放、恢复和同过程步骤不能充当新独立样本。归一化差值在 [-1,1] 时，第 t 轮 K_t 项比较分配 α/[t(t+1)K_t]，用条件 Hoeffding 和总和界控制全轮误接受率。失败轮仍消耗预算；缺失结果保留保守区间下界，不能填零或删除。

同一估计目标下，正的父模型增益门支持接受序列的高概率单调性。效用有界且每次要求固定正增益时，只能接受有限次这样的增益；这不是无限 RSI，也没有实现可选停止、持久统计 owner 或采用授权。原记录 **46 项确定性算术/输入控制通过**，子进程 exit 0，内部 0.237658184 秒、外层 0.432715430 秒；两源码 SHA 与 stdout 声明逐字相符。有理 atanh 级数及余项承担对数界证明；Decimal 是有限诊断，任意精度 Fraction 不是固定字宽 HIA 资格。原件明确 **0 新 Agent 任务、0 HIA native、0 adoption**。

固定来源：research/cell_system_review_20261231/rsi_acceptance_r0/ 下理论、reference.py、qualify.py、execution_r0/stdout.json 和 TERMINAL.json。关键 blob：理论 f0b9255d3d5181bedf03c487f25fcef76bf840a9；stdout 4cff3d45ce99ccc0df69f65c8846c5a288b6f03c。

## Finite native bridge R2：真实失败，native 仍为 0

原 ai395 单次任务使用固定 4959d900 源及已核 145,824B ELF，完成一次 HIA service 调用、两次编译 emission（含编码重发）。首个 baseline CoreVM case 达到 **10,000,001 > 10,000,000** 步而终止：正常完成 reference case **0**，candidate reference 未开始，native admission / owned native / total native 均 **0**。外层 **exit 1、19.354855492 秒**；不是外层超时，也不是已执行的 native 测试失败。

buffer reference 分支固定 1,000 万步，原标量 steps 参数不会给它增额，context budget 也没有该字段。增加 wall/RAM 或跳过 reference 都不能关闭此门。须在同 ABI 下减少参考执行工作，或另行版本化 reference budget 并重新资格。异常在 native owner 获取前发生，未有 explicit service/journal close receipt，不能称 OWNERCLOSED；外部总费用和全搜索成本仍不完整。本次只读公开原件，没有重取并亲验私有 ZIP。

固定来源：finite_native_bridge/PUBLIC_RESULT_R2.json，blob 910da7ccc0509441a1e85fbdeefb5b2585f4eddf；REFERENCE_STEP_BUDGET_API_REVIEW_ZH.md，blob dc52368a9ff536535bb5010ef1f34c6b064dd715。

## NDU：六组原 ordinary 资格共 56 方法通过

已读原 terminal、unittest stderr、supervision 及测试源码。数字属于原执行，本审计未重跑：

| 原组 | 通过 | unittest 秒 | 实际范围 |
|---|---:|---:|---|
| robust9 | 9/9 | 0.483 | 固定小图 TV 极值、零质量轴、共享子节点、预算和晚失败 |
| bridge11 | 11/11 | 0.737 | paid face 零权重保留，同一 bound→Gap、费用/scope/失败传播 |
| is12 | 12/12 | 0.060 | 合成历史证据 codec：subnormal、mask、非有限 padding、缺失完成不给质量 credit |
| pstar8 | 8/8 | 1.038 | 旧三遍方案完整新 P* 重估，value/gap 不混拼 |
| two-pass9 | 9/9 | 0.453 | 同次叶值、完整选中 P* 第二遍传播、原 Gap 及失败前缀 |
| h36seven | 7/7 | 0.311 | 一至两个剩余 slot 的原 solver、WAIT/TAIL、原结果与计数前缀 |

40 个旧组方法加 16 个后续方法，共 56。六组新增模型、训练、owner/capture/outbox 和 native 集成运行均为 0。个别方法确有原 work/counter 的实际断言，但包装层 source_planned_call_counts 仍是**静态计划**，不能报成新动态总调用测量。原 supervision 支持退出和子进程回收；未提供的 aggregate cgroup memory、物理总成本不得补写。

Two-pass 保持同 weights、paid face、费用和完整概率行，不能拼接旧 P0 的内部梯度。**78,814,264 是逻辑工作预留上界**，不是实测 primitive 数、CPU 或加速。九方法包含三次公开正常返回、五个预设失败及一个私有 full-RHS 拒绝，不等于九次成功完整求解；也不提供全局策略最优 gap。

H36 理论是冻结条件策略族的后向组合，最多五策略的 180 solve 是计划上界。七方法只执行一至两个剩余 slot，**未执行完整五策略族、36 层全图优化或自然多模态质量比较**。family gap 不能外推任意自适应策略。

固定来源：ordinary_robust_bridge_is_pstar_actual_v1/README_ZH.md（5e34b11bb4a2408baa7e20c434bac4523ace0f87）；two-pass 原接受记录 45119b3ab08b57a0a3a9205b713138496cffa0da；H36 七方法原接受记录 41edb993cd5a41314b3803ad61f1c31a5ed8d73a。完整相对路径及终态/source hash 见 SOURCE_INDEX.json。

## 真实多模态读出存在，但新目录引用的是同一份旧执行

不能把六组的“0 新模型调用”写成项目从未有真实读出。新 H36 basis 引用的 NORMAL_RESULT 与旧 natural_inputs/four_modal_ndu_joint_v1/actual_rog_v1/results/NORMAL_RESULT.json 同为 **7ca1e3d831ac591484ab963acafffa8af211f726**；RUN_RECEIPT 同为 **97d4e57c732b6453f43fa3902cc4a810592bc3dc**。两份在 03a87690 基线已存在，故新增目录不是新实验。

旧 normal 路径走完 36 slot，完成 text/image/speech，video 未启动并清理；记录 **20 neural calls、171 events、2,532,864 dense MACs、19,536B 输出**。normal 的 native setup 为一次；整个 full qualification receipt 的三次 NDU invocation 是另一统计范围。原 full science **13.712519341 秒、exit 0**，源码/输入不变，2GiB aggregate cgroup 回执存在；**training_updates=0、tail_recovery_coverage_complete=false**，公开 archive 不含私有 tensor 原字节。

这支持旧冻结输入及 owner 流程上的有限实际读出，不能借给新 two-pass/H36 family 与生产消费者的整合资格，也不证明学习收益或通用模型质量。

## Owner、CI 与目标边界

C1 retrieval 此次为格式续接：原 scoped fix exit 0、原 wrapper scope failure exit 1 均保留；新 fmt exit 0，3.305690958 秒。13 最终源回读、原 12 受测候选未变；**新测试 0、clean_main_integration_qualified=false**。旧 23 方法仍属于带 Stage1 overlays 的原组合。来源 FORMAT_CONTINUATION_RESULT_R0.json，blob a8fbbdcb044857215794fcc34ccbb18679f060ca。

本 cut 生产只改两处 PoisonError 方法引用，没有新增轨迹 observer、Memory 数值正式评分接线或参数自动采用。独立 PR 和 source-only 组合须各自保留实际基线及原生资格，不能借 83 个研究提交宣布所有 blocker 已闭合。本轮新增实质是有条件接受理论/算术、有限 ordinary 数值资格及完整失败证据；历史来源→有效评分请求→兼容已选 Memory 材料→下一真实授权 RunStart 的同链资格继续按独立工作推进。

## 固定链接与留存

所有来源均固定在：
https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a884f135ec66e39cb191aa7ca4790d348af0cab0

本次目录为 continuation_r2/latest_a884_review/；MANIFEST.json、TREE_HASH_PROOF.json、TREE_QUERIES.json、DELTA_FROM_03.json 给出完整覆盖依据；SOURCE_INDEX.json 给出实际读取的 47 份内容身份。目录盘点、源静审、原运行回执和本代理新增执行数在 AUDIT.json 分列。
