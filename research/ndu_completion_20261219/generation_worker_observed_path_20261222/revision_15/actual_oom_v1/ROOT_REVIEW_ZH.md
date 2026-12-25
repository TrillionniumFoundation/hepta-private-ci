# Worker v15：串行 Cargo 在 4 GiB 下的实际结果

源、AUTH 与所有运行参数已经固定；本次实际 H 为 `1a2aed8650a-d253-29549`。

- 六个 explicit_profile 测试实际通过；Worker 编译尚未完成，40 项目标测试不能计为通过。
- 当前 unit 的 5 条原始 journal 记录明确给出 `oom-kill`，内存峰值 4,294,967,296 B，swap 峰值 0。具体被杀 crate 未由日志识别。
- 原始编译 stdout 共 1,566,811 B / 1,380 条 JSON 记录，全部已读并分段保存；完整 RESULT、MANIFEST 与编译 receipt 均不存在。
- 本次与 v14 是两个独立的实际 OOM 记录；v15 已使用 `-j1`。

## 下一轮

选择新建 v16 任务，将任务内存上限从 4 GiB 改为 8 GiB，保留 `-j1`、默认 features、ci-test profile、target、全部 40 个测试名称以及其余数值上限。8 GiB 是新的显式资源参数，尚不代表编译成功。主机可用内存读数只是快照，启动前仍需检查。

原始测试输出、H 状态、journal 与逐文件哈希见同目录文件；相同的 patched-tree 原件通过完整 SHA256 和字节长度复用已出版副本。没有重跑 v15。
