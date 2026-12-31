# HCSN 研究审计与直接赋权交付索引

日期：2026-12-27，America/New_York。

本轮已在 CPU 直接写出三档真实稠密事件 HCSNStem，完成完整 GPU 数值功能资格，并实际安装/撤回 CPU 构造的头权重补丁。仓库已有分支的三档数据驱动模型保持独立身份。

| 标签 | 实际参数 | 非零参数 | 参数张量 | 冻结功能检查 | CPU/GPU 诊断 |
|---|---:|---:|---:|---:|---|
| 0.1B | 100,824,092 | 100,798,464 | 208 | 18/18 | 通过 |
| 0.5B | 503,687,196 | 503,623,680 | 256 | 18/18 | 通过 |
| 1B | 996,692,508 | 996,436,992 | 320 | 18/18 | 通过 |

## 阅读顺序

1. [ARCHITECTURE.md](ARCHITECTURE.md)：当前主架构、角色合同、直接赋权及准确边界。
2. [BRANCH_FOLLOWUP.md](BRANCH_FOLLOWUP.md)：已有 RSI stem、真实 checkpoint、负结果及 main 之外的架构。
3. [CELL_REQUIREMENTS.md](CELL_REQUIREMENTS.md) 与 [CROSS_REPOSITORY_SCOPE.md](CROSS_REPOSITORY_SCOPE.md)：Neuron/Cell、owner、PFT 和跨仓接口。
4. [WEIGHT_PROGRAMMING_RESEARCH.md](WEIGHT_PROGRAMMING_RESEARCH.md)：正式文献、近期作者报告/预印本及不同无梯度协议。
5. [设计与来源](direct_stem/DESIGN_AND_PROVENANCE.md)、[CPU 构造收据](direct_stem/construction_receipt.json)。
6. [完整资格报告](direct_stem/remote_evidence/qualification)、[原始输出索引](direct_stem/DIRECT_EVIDENCE_INDEX.json)、[manifest 压缩包](direct_stem/direct_event_reports.zip)。
7. [实际三档头补丁](direct_stem/remote_evidence/qualification)及其父模型、source/profile 身份。
8. [预算控制结果](BUDGET_CONTROLLER_RESULTS.md)：真实改善、完整失败场景与 80 条原始轨迹。
9. [当前本地会话续算](direct_stem/local_session_v1/README.md)：reporting v2 源栈、严格字节一致、十项身份拒绝及 16 项测试。
10. [原生两状态 HIA 递推](hia_renewal/README.md)：Core、机器码、6,144 步对照、显式验收门和保留的初次失败。
11. [最终交付状态](FINAL_DELIVERY.json)：准确模型身份、已完成范围和原目标的剩余要求。

## 模型与执行位置

主机为 Pocket4，根目录 /home/alex/hcsn_direct_c7da57679085。三档模型在 models/0.1B、models/0.5B、models/1B，每个目录都有真实 NPY chunks 和 manifest。Git 保存完整可重跑构造器、完整 manifest 压缩包、数值资格和实际小型头补丁，多 GB 基座留在模型主机。

原始 GPU 输出位于 qualification/*_artifacts/numerical_outputs.npz，文件摘要与大小在索引中。GPU 为 AMD Radeon 890M；ROCm 的 Torch 接口使用 cuda 名称。CPU 赋全部权重和编辑，GPU 仅测试固定模型。

## 核心重现命令

~~~bash
python -m tools.hcsn.direct_stem_20261227.program --preset 0.1B --output /absolute/new/model
python -m tools.hcsn.direct_stem_20261227.qualify --model /absolute/new/model --output /absolute/new/result.json --device cuda
~~~

其余规模用 0.5B 或 1B。输出必须是新路径。构造仅依赖 NumPy；消费者资格还需 Torch，精度/设备/source 与历史记录分别绑定。后续可靠性改动不能追溯改写冻结 v1 的数值结果。

当前资格器已升级为报告可靠性 v2：保存异常前累积数组，以合法 JSON 明示 NaN/Inf，并标注 CPU/GPU 比较为独立诊断。12 项故障注入测试通过；真实 CPU smoke 正常完成，另一次在实际前向之后注入异常的运行保留了数组、traceback 和 NaN 诊断。三档 GPU 历史结果仍绑定 v1 @9f307033，没有重标为 v2 新结果。见 [v2 集成回执](direct_stem/reporting_v2/integration_result.json)。

当前 session_replay_v1_2 明确固定 reporting v2 的全部 11 项来源。真实未编辑 0.1B 在三个独立 CPU 进程中完成 3+4 事件保存/续算；hidden、七个 heads 和终端 b/ready 原始字节全部一致，十项身份拒绝与 16 项单元测试通过。历史 v1/v1.1 保留在其冻结源栈下；当前复现入口及完整边界见上述会话说明。这项证据覆盖本地同机 CPU continuation。

两状态 Q24 仿射递推已通过实际 HIA 机器码执行：268 个服务案例与 6,144 步独立轨迹通过，整数参考每步一致，独立 Float64 最大状态误差约 1.34e-6。最新资格器使用显式验收，记录 optimize=0，拒绝 -O 和已有输出目录；Core、ELF、数值场景及阈值未改变。完整矩阵、通道、RMS、门控与输出头仍按其独立 HIA 集成任务验收。

## 不同实验族与完成范围

direct_stem_20261227 是两状态稠密事件主候选。foundation_20261227 的四维格点场、紧凑场、稀疏规则及预算控制器是三状态数值组件。两者都有历史约 0.1B/0.5B/1B 工件，但输入、计数、方程和任务不同，不能混算。

七个事件头目前是明确坐标探针。数值功能通过不等于语言/多模态 foundation 能力、完整 RSI 或生产 Cell owner 已采用；输入语义、长期记忆、实际根 NDU、owner 生命周期与整条 HIA 路径仍按 ARCHITECTURE.md 的条件验收。
