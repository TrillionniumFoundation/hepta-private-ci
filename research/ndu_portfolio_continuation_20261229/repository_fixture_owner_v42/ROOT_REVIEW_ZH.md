# V4.2 仓库 fixture 准入后继审查

Root 已全文取回 56 件完整包 723125 B / a83be09af0ec4b63e5ba3da0f23af2a2d801f6bcf359bb7ea990cfa05d5c4e08，并核全部成员原字节。全文读取 PREPARE、binder、六份差分、资源合同、README、失败关系与纳秒整数保全记录；对照已审 V4.1 owner 与同一 V4.1 Rust 源 freeze。

变化仅为两条已经存在于原 TEST2 status_after 的精确临时路径加入 before/after 预期，文件和父目录 identity/hash 前后核同。它们保持原地，不删除，不输出正文，不放行其他 dirty。原 V4.1 准入失败保留为 applied_prefix=[]，新请求不用旧 key 重跑。

同一 14 运行源、3 fixture 改动、14 项菜单、677636 B 部署原文和原正常命令均不变。NORMAL 的 core/full 阶段增加 source_after==source_before 断言；FIX/FMT 仍允许预定格式变化。BUILD 只接新准入路径。

Root 逐字核 H_REQUEST 的 stdin 等于 CONFIG，源码参数等于 PREPARE 原文、配置 SHA 参数相同，-I/-B/-c 五参数合同、唯一 key、H1800/CPU200/4GiB 相同。原始 residues JSON 字符串直接保留；没有将 JavaScript 不安全纳秒整数重新序列化。

允许唯一 V4.2 准入后，在 H exit 0、完整持久双流 EOF、完整 RESULT/归档均相互匹配后，用实际 parent 原字节构造正常 helper build→core→full→fix→fmt。任何失败保留真实前缀并阻断后继。不得仅凭磁盘 passed 字段推进；不得改失败 gate 或跳过正常测试。

BUILD 核 target inode；NORMAL 依赖固定路径和任务独占，不把它表述为逐阶段 inode 证明。完整仓库 byte admission 与语义审阅覆盖继续分别报告。本记录尚不宣称 V4.2 准入、build 或测试已成功。
