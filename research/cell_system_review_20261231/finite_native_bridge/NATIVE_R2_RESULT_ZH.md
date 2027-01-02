# 固定 Bellman HIA 桥接：R2 实际失败与下一修复点

日期：2026-12-31（America/New_York）。

在独立 ai395 工作区、固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3` 及已冻结安装/输入下，唯一 R2 实际启动一个 HIA service，完成一次 emit 和一次编码复核重发射。得到的 ELF 为 145824 字节，SHA256 `9738afa1be18a752b607bf0dada64535f29b7e2518d65ac01f7e4642ee6c61d6`，与预定原件完全相同。

原资格流程在 baseline CoreVM 第一个 case 的 10000001 步触发每例 10000000 步上限。原报告 outcome=budget_exceeded、planned_workload_complete=false；一个 case 生成了预算终止报告，正常完成 case 为 0。该 reference 子进程确定终止，wall 为 9.383853094 秒。整个失败 wrapper 为 19.354855492 秒；原 HeptaRuntime exit 1、timed_out=false、输出完整。candidate reference 尚未开始，native admission/owned/native 总调用均为 0，也没有获取 artifact owner。

根直接核对原 measurements、evaluation receipt、cost ledger 和失败记录，并逐项验证私密原件 ZIP 内 103 个 manifest 成员（总计104成员，1260921字节）。记录明确保留 external_costs_complete=false 和 full_search_cost_complete=false。异常清理路径会调用 service/journal close，但原实现没有这次 pre-owner 异常的显式关闭回执；不能写成 OWNER_CLOSED 已验证。回收证据没有重执行。

固定原接口的 source-only 审查确认：buffer reference 的 10M 上限在 service 分支中固定，context/profile 没有可用的 step 参数，增加 wall/memory 不会改变它。下一步优先在合法 HIA 操作和相同 ABI 下消除固定宽度的无效清零/扫描成本，推导新候选的可组合计步上界；如果需要扩预算，则必须使用新的版本化合同、源与安装身份并重新准入。R2 保留失败，后续不跳过 reference，也不把扩大预算记作算法收益。

实际计数与摘要见 [PUBLIC_RESULT_R2.json](PUBLIC_RESULT_R2.json)，接口依据见 [REFERENCE_STEP_BUDGET_API_REVIEW_ZH.md](REFERENCE_STEP_BUDGET_API_REVIEW_ZH.md)。本节没有给 HIA 原生数值行为或 RSI 收益新增通过结论。
