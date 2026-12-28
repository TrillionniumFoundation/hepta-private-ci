# 实际 HIA 功能资格协议

两个独立的 unsigned Core 程序及各 92 例工作负载在远端提交后，按观察到的 HIA catalog 和原有管理员配置执行。原始大整数 JSON 必须逐字节传递，避免将 u64 上限经过 JavaScript Number 重编码。

每通道保留 workload、objective、cost policy、source，创建独立 context，导入候选，核验 Core admission，再以 canonical lowering 生成 shared 原生文件。原文件和 build receipt 随后接受 encoding check，并额外请求现有范围的 independent native refinement，完整记录 unsupported 等结论。最后在隔离子进程中回放全部原先冻结的合法返回与越界 trap 用例。

此轮目标是实际编译与函数行为。baseline 与 candidate 使用同一生成文件；`allow_unchanged=true`，没有性能提升主张，也没有生产 slot 的 adoption 操作。`expected_invocations=0` 表示没有假定未来部署调用；外部模型与发现成本未知，明确记 null/incomplete。

当前已发现的 independent native refinement profile 不支持本候选的 checked mul/div，且只支持最多 64 个 operation。候选 Call/Risk 的 checked 算术已有 841/925 个。因此该证明路径预计 unsupported；这不会被编码一致性或有限工作负载结果改写成全输入机器码证明。功能资格所要求的 Core admission 和 encoding check 均保持原 profile；没有降低一个原先要求全域机器证明的验收目标。

上下文预算每通道至多 1 个候选、512 MiB 地址空间、120 秒 native wall、1800 秒总预算；有限工作负载 repetitions=1，warmup=0。工具产生的成本、失败、未知启动及恢复观察均保留，不把构建或发现时间隐藏为零。传输未知时按原 request/job 身份观察，不另开相同的执行。

接受范围是 90 个合法返回用例与 2 个越界 trap 用例的实际原生一致性，加上单独的源级全域单调性与误差证明。它不证明完整 HCSN 的原生训练、浮点或张量支持、GPU/NPU 性能、BP 算法或训练提速。
