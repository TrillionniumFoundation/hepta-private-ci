# Newton-PCG v2 根审阅与发布说明

本审阅接续 ROOT_STATIC_REVIEW.zh-CN.md 中已发表的 v1。v1、最初 12 项回执和初始化失败诊断均保留；当前文件不追溯改写旧结果。

## 已核对的变化

v2 把首次 state 评价、梯度范数和预条件求解纳入结构化错误报告。初始化失败也保留已经消费的 objective_gradient 次数，返回零参数不变、零接受步和未进行终态评价的事实。构造前失败可记零次；不可归类的逃逸异常将未知次数留为 unavailable，不填虚构的零。目标、完整词表梯度、HVP、PCG、Armijo、原坐标 1e-7 门及总 10,000 mixed-oracle 预算保持。

root 已读取完整 v1 core/tests/首次回执、完整 runner/资格器、v1→v2 diff、v2 实际 14 项回执及独立 2 项初始化失败重放。还核读独立数学审阅 v1/v2。没有把静态审阅计为新执行。

## 冻结的执行范围

- 最终 core SHA256：963d02e398b44c7e8eb1a615950fbbd3b6997b26ed122044c6cc739141eb8265。
- 最终 training-only runner SHA256：b2e2c38b406ce6b7294303a4c4a4ff15c4bd8e93efcf9f7c2e686e20c208d88e。
- 最终 NEWTON_SOURCE_FREEZE.json SHA256：36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba。
- 核心与测试实际 14/14 通过。evidence_v2_local_test/ 保存该次运行四源原字节和回执，其中 runner 为元数据说明修订前的 3fe47a6bd89d2eb6b477ea4ac257163f44536409。
- 最终 runner 后续只澄清了读取旧 selection 校准元数据与不读取校准 tensor 的区别，经过静态审阅和 py_compile；不能由先前 14 项回执声称最终 runner 已跑自然训练。
- 独立 2/2 重放仅验证两个初始化异常路径及其精确计数传递，另存原件，不充作自然任务结果。

## 真实任务门

原 ROG 正式 fit 1a287af7ccf-774e-464e 的终态和完整 selection 未恢复。必须沿原身份恢复，再对原 18 项候选做独立封存审计。最终补充 solver 必须在原冻结 v5 环境通过 16 项资格（本地核心 14 + 原 Torch 兼容 2）。本地与主运行环境均没有 Torch，未以其他依赖版本替代该目标门。

随后才可使用原训练缓存，从零执行原九组同目标 Newton 补充。该入口不加载模型或最终测试，也不使用旧校准数值调参。原 LBFGS 失败、各自成本和原 selection 保留。补充训练不是实际 FP32 安装、同规则校准或最终泛化评估；这些后续入口尚未执行。

CONTINUE_COMMANDS.zh-CN.md 给出冻结参数和必须从原件取得的 selection/audit SHA。原件中的 /tmp 和 ROG 地址是当时来源及未来执行上下文，不是本地仓库具有这些远程文件的声明。原始 freeze/index 里的 publication_pending 为生成当时状态；是否发布以实际包含这些文件的 Git commit/ref 为准。

## 完整成本与结论

mixed-oracle 分类只是工作账，不能把 HVP、线搜索、目标/梯度和矩阵投影视作相同成本单位。核心通过与数学正确尚不能证明自然文本收敛、模型质量改善或去中心化收益。本文没有将开放的最终训练目标标为完成。
