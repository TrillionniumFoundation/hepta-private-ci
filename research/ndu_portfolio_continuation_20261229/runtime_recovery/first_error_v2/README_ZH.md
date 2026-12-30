# Runtime：保留首次错误的实际回归修复

对现装版本完整源码和原标准套件接线后，Router 运行 50 项，原输出报告 4 failures、26 errors；Colab 运行 74 项，8 failures。它们是实际失败记录，未用较小的 48 项 CPU600 测试替代。

## 已修复并实际验证的部分

`Ledger.problem` 原来将后续 FileNotFound、Timeout 等错误写入同一字段，抹掉首次尚未解决的 dispatch / observation 错误。canonical 41091 已存在的修复使用 SQL `COALESCE(error_code, ?)`：只在字段为空时保存首错；正常且已核验的 receipt 由原 reconcile 路径清空字段。并发提交由原 BEGIN IMMEDIATE 顺序确定首个提交错误。

独立 v2 目录只替换此方法，并更新现有 release fixture 的对应源码 hash。其余测试方法和断言全部不变。重跑同一 74 项得到 70 通过、4 失败；首次错误文件的 5 项测试全部通过，原先失败的 4 项由此闭合。

## 仍在处理的契约与生产缺陷

剩余 4 项失败分别涉及 `private_inputs: null` 新响应字段，以及 readiness 从“全历史准入”变成“已认证 adapter 能力”的合同变化。旧断言保留作为差异证据；需要按现版本的实际入口补正确的兼容与安全回归，不能改断言后直接宣称旧套件通过。

独立源码追踪确认，新请求库存准入还未检查 assignments 列表数与 consumption count 的矛盾；allocation 的通用异常丢失原阶段和安全类型；Router 在 error.details 为字符串时还会发生 AttributeError。这些是后续生产修复对象，与 readiness 的版本选择分别处理。

本次没有安装候选、重新派发旧未知任务或确认远端停止。原 R363 和 typed Z0 都继续按原请求调和，当前仍无科学程序执行证据。完整前后日志、源码身份和私有控制原件已保存。
