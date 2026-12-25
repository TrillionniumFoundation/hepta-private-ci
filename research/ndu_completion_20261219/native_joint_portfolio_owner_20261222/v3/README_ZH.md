# 原生 Joint Portfolio Owner V3 交付

日期：2026-12-22（America/New_York）。

## 本次完成的接口

本版本把 MP1 的付费输出状态机与冻结的经验联合转移律、冻结的 entropic continuation 表连接起来。每次决策覆盖当前完整合法动作菜单，保持 successor 与 net reward 的联合配对；选定动作在最终控制检查后才改变 owner。实际反馈通过同一联合支持集与物理后继校验，支持 refine → feedback → paid Emit → sealed 的完整本地会话。

V3 在每个动作完成 prediction 后，用 checked arithmetic 计算并累计 3N 预留，在 physical shadow 检查前准入并保存；prediction 前后与逐 atom 都有相同 control 的检查点。失败保留已经准入的预留，owner 状态不变。低预算情形先报 OperationBudgetExceeded；缺失合法动作律保留完整菜单并拒绝决策。

evaluation_cost 的第一项是已准入的 entropic 工作预留，第二项是 decide 的累计主机 wall time。构造期、反馈与后端完整计算成本需要由调用者另行记录。该预留不是 MAC、CPU 指令数或已执行 neural forward 次数。

## 实际验证

| 阶段 | 原始 H job | 实际结果 |
| --- | --- | --- |
| just test --locked -p codex-hepta-ndu -p codex-hepta-bellman-operator | 1a2a4be5698-d253-15e54 | exit 0；228 / 228 passed |
| just test --locked -p codex-hepta-agentd --test joint_portfolio_owner | 1a2a4bf00e1-d253-15e67 | exit 0；6 / 6 passed |
| just fmt | 1a2a4cdbe25-d253-15faf | exit 0；stdout / stderr 均 0 bytes |
| just fix --locked -p codex-hepta-agentd -p codex-hepta-ndu -p codex-hepta-bellman-operator | 1a2a4cdee9e-d253-15fb4 | exit 0；完整 stderr 98,830 bytes |

四项均有 output_complete、output_durable、terminal_publication_confirmed 与双流 EOF。V3 原 owner 测试身份从限定时间窗和本任务 cwd 的原始 request 元数据恢复；该测试没有重复执行。fmt / fix 后没有再运行测试。

Clippy 保留 114 条 warning 起始行；其中 MP1 二进制复用模块报告 eligible_actions 未使用。完整 warning 和编译输出均保留在对应日志中，exit 0 不代表无 warning。

最终 6 个交付源文件逐字节等于 V3 实际测试输入；受控工作树 10,433 个源文件全部等于测试前快照，TEST_TO_FINAL.patch 为空。scoped fix 对无关 compaction_checkpoint_host.rs 的自动修改已保存审阅记录并还原为测试过的原字节。生成的 junit.xml 单独登记，不混作源码。

## 发布顺序

源基线为 f4bb6180ce8fb596e2ef44a887fdb39259cc276d。验证副本的本地 Git HEAD 为 7dc01fd59ef1e867ea4e3c1487ee28ee815f9b1f；SOURCE_MANIFEST.json 明确区分两者。

| 组 | 文件 | 实际 changed lines |
| --- | --- | ---: |
| 01_joint_owner_prerequisites | NDU state-machine API、合法动作枚举与冻结 continuation 读取 | 104 |
| 02_joint_portfolio_host | joint_portfolio.rs 与 agentd 显式导出 | 456 |
| 03_joint_portfolio_contract_tests | joint_portfolio_owner.rs | 463 |

各组 diff 和完整 FINAL.patch 随交付保留，分别发布即可满足复杂变更每组低于 500 changed lines 的要求。

## 作用范围与下一层接口

该实现作用于 MP1 固定成本配置、冻结有限经验联合律与本地 typed host。AuthorityPosture 保持 DENY_ALL。完整多模态系统还需要将真实 encoder / generator / evaluator 的执行结果接入观察者与后端，建立跨模态奖励标定及可验证的成本记录，再进行端到端收益与泛化评估。此处的 234 个 Rust 测试是状态、联合反馈、菜单完整性、预算与取消控制的功能验收。

本包包含 6 个最终源文件、分组与完整 diff、四项实际验证的完整输出、源码与工具身份摘要。10,433 文件的完整前后身份清单位于 SOURCE_MANIFEST.json 中记录的 ROG 路径；压缩包不包含整份仓库和 Cargo 依赖缓存。所有原始私有恢复记录保留于 actual_v3 与 delivery_v3 的对应目录。
