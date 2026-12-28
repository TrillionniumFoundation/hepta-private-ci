# 物理 target-Gram 本地阶段控制器定向审阅

本次只修改 run_local_stage.py，并新增本审阅与 test_local_stage_review.py、SYNTHETIC_CONTROLLER_REVIEW.json。没有修改 owner_worker.py、coordinator.py 或数学算法。没有读取真实矩阵、checkpoint/head，没有发起远端科学任务；没有重复 worker 数值内核的广测。

## 修复的具体缺口

1. **冻结项可被省略。** 旧检查只核对 freeze 中已经列出的文件。现在要求父 candidate / 父 RESULTS、offline case_03 proposal / offline RESULTS 四项全部存在；父 candidate 固定为原失败候选 SHA。模型必须与原 margin 注册的六个 SHA 完全相同，不能用另一组自填的模型摘要替代。
2. **初始 manifest 信息不完整也可通过。** 现在要求协调器矩阵、两个 owner INPUT、两个 phase_1 request 的五项初始 binding；检查 schema/protocol/run/source commit 格式、model 目录、完整 freeze 快照与 owner 初始请求身份。所有本地引用必须位于本 run 目录。
3. **阶段之间 B/C 或统计变化缺少闭合。** 每个控制器终态记录 consumed input_bindings 和 generated output_bindings。phase2/3 必须验证之前所有 controller 的完成/接受状态、源与 manifest 身份，以及 B、C、统计、请求、raw result、transport ledger 等字节。缺失 binding 不能当作未要求检查。
4. **结束前未重查本阶段实际读取的文件。** 现在分别复查 source/model/input freeze、run manifest、前阶段 controller、全部本阶段输入及输出。一个复查失败不会跳过其他复查。中途改变 transport ledger 或上一阶段 B 会使最终 complete/accepted 为 false，同时保留 observed_algorithm_acceptance 的原始观察。
5. **失败/重放可能没有终态记录。** 所有可捕获失败都会尽力创建独占写入、flush/fsync 的终态记录。已有 canonical controller 终态不会覆盖；重复调用另写 CONTROLLER_REJECTED 记录。phase1/2/3 在计算前写独占 STARTED 标记，已有标记或阶段输出会拒绝重放未知状态。prepare 在目录尚未生成即失败时，也会留下失败目录与终态。
6. **运输未知超时标志过宽。** 只接受明确的 JSON false，unknown/null 不视作成功。仍要求两个 owner、固定 host alias、succeeded、exit0、非空 job ID 和源/input/request/downloaded result 的逐项 readback 摘要匹配。

## 验证

test_local_stage_review.py 的 **40 项定向合成检查全部通过**。测试使用临时目录中的 JSON 和不含矩阵的 opaque toy 字节，替换 numerical process_phase 回调；真实 controller 的检查、read_bound_result 绑定、阶段流程和 finally 路径照常运行。固定模型身份在 fixture 内替换为六个合成占位文件的摘要，因此测试没有触及真实 checkpoint。

检查包括完整三阶段链，缺失四类原始输入，模型映射错换，缺失 local binding，坏 source commit / model 路径 / freeze 快照，未知运输终态、错误 readback，阶段前 B/C/owner-statistic 改变，阶段中 transport/B 改变，前控制器遗漏输出摘要，原始执行异常、已有终态与 ambiguous STARTED 的重放拒绝，以及最早 preflight 失败的终态保留。

结果报告的真实 saved-matrix、checkpoint、head/model 和 remote-dispatch 计数均为 **0**。合成 receipt 中的 job 标识只服务控制流测试，不计物理运行。

## 冻结前集成要求

SOURCE_FREEZE.json 的 files 至少包含 owner_worker.py、coordinator.py、run_local_stage.py、PROTOCOL.json、test_physical_target_gram.py、test_local_stage_review.py 和 ../output_margin/margin_qp.py。input_files 必须包含：

- ../output_margin/actual_run_v1/case_03_margin_qp_candidate.npz
- ../output_margin/actual_run_v1/RESULTS.json
- ../target_gram_margin/actual_matrix_comparison_v1/case_03_proposal.npz
- ../target_gram_margin/actual_matrix_comparison_v1/RESULTS.json

model 必须为控制器 MODEL_SHA 中原登记的六项映射。source/input 冻结可额外绑定 root 已取得的 RESOURCE_ADMISSION.json 等归一化准入记录；加入 input_files 后，prepare 的 manifest 自动带入该冻结快照。不要在 PREPARE_CONTROLLER 已生成后重写 RUN_MANIFEST，因为该文件本身已属于 prepare 输出 binding。

root 继续从 hAPI 的权威状态与逐字 readback 生成 phase_n_transport.json。此控制器验证这些归一化绑定与终态；它不会把本地 fixture、socket hostname 或 host alias 字符串当作实际物理执行证据。原始外部工具回执和准入证据仍由 root 保存与核对。

当前没有创建新的物理 SOURCE_FREEZE，没有运行 prepare。待 root 冻结发布后才能读取真实矩阵执行。
