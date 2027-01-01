# handoff8 原失败的两处最小修复

原 Colab v1 在 H0 接入处抛 UnboundLocalError，0 次生成，完整失败保存在相邻 handoff8_colab_v1_failure 目录。此改动修复生产闭包的局部变量绑定，并修复 owner 对失败候选的验收分支。

admit_handoff 的内层 compute 将 evidence 显式绑定为默认参数；仍先保存原引用，再冻结和验证本地副本。其余状态、资格门、费用、decoder、mask/address 规则保持原源码。

新 owner 在读取原 WORKER_RESULT 后立即保存失败原因，再执行原保存原字恢复及源码/输入身份核对。只有 PASS worker 进入 success-only accept；q 的字典类型在下标访问前验证。已有 owner 第一原因不覆盖，worker 原因进入后续错误。

INDEPENDENT_REVIEW.json 保留完整独立审查和两处窄差分。它是源码审查，不能冒称新运行通过。后继请求 v2 仍需正常资源计划、唯一执行及原八项资格，原价格、资源上限、输入和测试菜单不调整。原源码完整旧版保留在历史提交和失败证据中。

生产模块由既有部署包承载；仓库该目录没有独立 raw32_generation_handoff.py。PRODUCTION_SCOPE_FIX.patch 记录其唯一行改动，完整修复模块随下一份完整部署 SOURCE、合同和物理准备记录保存；本次同时保存可读的 owner 与独立复核。
