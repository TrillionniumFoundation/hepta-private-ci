# 第八阶段：不同实际 Memory owner 的拒绝控制

后继基底为 `116abe9e745ff4e32190670f0e1403898a00d67a`。新增控制只改变已有测试 support 和第一个正例的检查，不改变生产入口、来源权限、Cell 目标或原四个顶层测试函数。

原 DriverHost 已在同一真实 Fleet 注册两个 agent，并在启动 Agentd 前打开各自来源 store。本控制打开那个已注册的第二个 store，核对其真实 owner ID，明确与外部原轨迹 store 不同；没有新起 daemon、重绑进程 HOME、复制 Memory 记录、重签原 Replay 或伪造观察。

采纳前，在原提案、实际 publication、正确两 owner 与正确 successor 都已存在时，仅替换 source_owner。要求 Source 拒绝且无 adopted receipt，bundle/state/CURRENT 与历史 ACK 保持原状；正确原来源随后仍可使用。

采纳后和第二个独立原请求实际编码后，分别替换 next_source_owner、training_source_owner，另一个保持正确；两次均应在 head-owner 尝试前明确 Source 拒绝。随后两份原来源重新准入，原实际 current-use 与正确正例继续成功。最终实际 MCP / 模型请求计数保持原 2 / 4，不能把拒绝检查计作新增有用模型工作。

当前四个顶层测试仍未运行，新增检查为未编译源码；`116abe9` 的既有独审不自动覆盖本后继。42ca 的七项实际通过也不是本后继执行结果。另一 source owner 的拒绝控制不等于跨运营商成功部署、来源同时撤回的线性一致事务或跨进程恢复；采纳后恰在重新读取之间撤回的竞争仍需另外处理。
