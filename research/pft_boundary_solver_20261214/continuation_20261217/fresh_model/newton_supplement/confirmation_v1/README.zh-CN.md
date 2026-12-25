# Newton 实际安装与最终确认

本目录先发布源码和协议。此提交尚未执行新校准或最终测试，不能把源码冻结、19 项有限风险检查或外围 toy 进程检查当作模型质量结果。

冻结入口为 `NEWTON_CONFIRMATION_SOURCE_FREEZE.json`，SHA-256 为 `42bef774bfcdc8e0f7fb01e65ed63ef4912507fb10139dd15e5ed385973a5467`。三个源保持独立的新 profile，原七源、原 18 个候选、原 D/B 选择和失败成本不变。`ROOT_SOURCE_REVIEW.json` 记录完整静态复审；`independent_review/INDEPENDENT_RISK_TESTS.json` 记录实际 19/19 检查，并明确没有加载模型、原缓存或最终测试数据。

执行顺序为发布并回读冻结文件、新校准并封存选择、原四组最终评估、新 parent/N 两组最终评估。外层实际计划必须填入冻结文件和阶段输出的完整 SHA，展开新源码与协议的逐文件 SHA，再标记 ready。仓库中的 DRAFT 计划均不可执行。三阶段使用不同的 create-only 输出目录和原始幂等请求身份；未知执行状态不产生替代任务。

`execution/confirmation_execution_drafts_and_selfchecks.tar.gz` 是完整草案与外围检查原件，包含 34 个文件，SHA-256 为 `86e7302e0708e8bd81b969f928df38c25ceb6069ad7fb1572614a41efd8e5671`。其中成功/exit7 是有限 toy 子进程；它们验证回执和失败日志，不代表真实模型阶段已经运行。

相邻 `../fp32_bound/` 预先给出安装舍入后的目标误差界和只读后处理脚本，已独立复审。它读取真实训练 NPZ 与安装 NPZ 并校验理想增量完全一致、安装增量摘要正确；在最终评估之后执行，不新增模型前向或 CE 梯度，不改变选择与门槛。

环境曾清理临时工作区。原科研结果由先前 GitHub 归档恢复并核验，未重做已经完成的 18 候选训练、16 项目标环境资格或 9 候选 Newton 训练与独立审计。新三个源逐字恢复后立即保存 Git blobs；修复前源码与失败计数差分保存在 independent_review，保留可复核的变更来源。
