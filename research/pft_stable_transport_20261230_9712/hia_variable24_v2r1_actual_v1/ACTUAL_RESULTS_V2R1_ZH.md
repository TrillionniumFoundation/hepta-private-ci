# Variable24 V2R1：有限原生路由资格实际结果

## 结论

新命名空间 `pft971240-q16-variable24-v2r1` 的唯一正常链已完成：8 个 mutation、1 个 context、2 次构建、48 次 VM、48 次 native；一次只读保存记录检查 **326/326 通过**。24 个冻结案例在 baseline/candidate 的 VM/native 四组观察中全部符合原字面预言，外部 readbuf 的完整快照 SHA 保持。未调用 adopt、模型或旧科学任务。

这是固定资格 workload 的功能与资源观察，尚未接入 140 hidden 或模型。有效 roster 只覆盖 N=1、2、12；N64、分配失败注入、全输入机器 refinement、owner/CAS 和多机性能均未在本次执行。

## 原拒绝与新身份

旧 V2 唯一 context 因 module=`pft971240.q16.variable_cell_index.v2` 明确拒绝 E_HIA_NAME。原注册 UNKNOWN 的同 request-key 对账、注册成功原件及已知拒绝全部保留；旧链没有 candidate、build、VM 或 native。worker 的 exit0 只代表拒绝报告正常交付。

R1 只把 module 改为 `pft971240_q16_variable_cell_index_v2`：同长替换，所有算法、4 函数、27 块、195 个 source op、24 案例、ABI、profile 与预算不变。raw Core 为 33359 B / b992e2dedbe0ecb26f0d8a8360da6a01fb8377d358bb2e494610702a3184524e；canonical 去最终 LF 后为 33358 B / bcdcca85c3d02a05d55119cbd368f8fa64299eaeda3cf46ef90e2339e2279d39。冻结源 tree 为 65937add55f680e7bcb1b56a87a8f29b7a65e89d，freeze SHA 为 bc40cee8098927040994b9fcf4ddaec3f6b884f1b0559545a80f0a3ed5c4c8bc。

## 实际机器观察

- 24 案例每 role 各执行一次，warmup=0、repetition=1。两 VM batch 及两 native batch 均 returned、exit0、termination_confirmed=true；无 native trap。
- 每个 VM role 实际记录 9 次 cache allocation/free、1804 对 loan start/end；两 role 合计 18 次 allocation 和 3608 对 loan。每次返回 live owners/bytes/local loans/chains/chain nodes 均为零，cache peak 为 1024 B。这些是 VM 账本；没有把 native 的源级预期冒充 malloc 插桩。
- emit 与 encoding_check 各构建一次。完整重导出得到相同 object 与 ELF；这是同实现重新发射的一致性，不是独立 ISA 正确性证明。
- ELF 为 22224 B / 4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2；object 为 13600 B / 82abe0d3ca9ea7719b78ae35137aa964749a4e535066cf955791283bf6f9f03a。
- 同一个 ELF 充当两个比较 role，artifact_bytes 为 22224 对 22224，outcome=unchanged、improvement_ratio=0；无优化净收益或速度提升结论。

## 成本与包含关系

| 观察范围 | 原件值 | 解释 |
|---|---:|---|
| 第一至最后 coordinator 工具调用 | 95.253 s | 包含 context 前两个 artifact 注册 |
| context 计时窗 | 64.684 s | 原 coordinator 的 client timer；不是全链 CPU |
| 10 个精确请求 ledger entry 的 wall 和 | 7.818538130 s | 本请求前缀，含准备/只读/构建；不是全搜索成本 |
| 其中已带 context-id 的四 entry | 3.547322958 s | 上行子集，不重复相加 |
| evaluation 截至报告 | 4.941511588 s | 包含 reference/native 子过程及处理开销 |
| reference 报告 wall | 4.068559689 s | evaluation 内的范围 |
| 两个 native 子过程 wall 和 | 0.486011741 s | evaluation 内，含启动与快照开销 |
| native call timing 两 role | 413316 ns / 378731 ns | 含 ctypes FFI，不能据此声明加速 |
| 后续独立收取 collector | 592.027 s | 96 个 read RPC + 15 个 wait；不重跑科学 |

服务 CPU、wait4 rusage、峰值 RSS 未由这些接口返回，均保留 null。client wall、handler wall、子过程 wall 和 call timing 不是互不重叠的费用，不相加冒充完整 CPU。原 ledger 明确 external_costs_complete=false、full_search_cost_complete=false。此前简报的“64.684 s”精确指 context 计时窗；完整 coordinator 工具跨度为 95.253 s。collector 另有 8 个先行只读调用，原始回执全部保留，未归入 592.027 s。

## 原件完整性与公开范围

17 个 issued artifact 共 2315682 B、48 个内容页，在 16 MiB / 512 页 / 64 artifact 门内完整收齐并逐件全 SHA 核验。两份二进制只做字节收取，不再次加载或执行。所有原件已在任务目录 fsync 并完整读回；326 项保存记录检查不执行 Core。

全局 ledger 为 1892405 B / b0351f68ae589409f9f82d0a29c5368102eb04cea85009e1bfb0c0e2210480d1，含其他任务历史，仅私有 Library 和本地私有 custody 保全。公开 `CONTEXT_COST_PROJECTION_V2R1.json` 只选本 context-id 或已验证本链 request-id 的 10 个 entry，并给出精确绑定；不按相邻 sequence 猜归属。所有本 context 科学回执、两份构建证据、源、字面 workload、完整 object/ELF 与完整 measurements 均随公开包交付。

原 linker stdout/stderr 字节在两份构建回执中以 hex 完整保留。VM/native 子过程返回了完整结构报告及 stdout/stderr SHA；未返回的原始子过程 stdout 不能通过重新序列化报告冒充原字节。完整 caller 工具响应、分页、状态和全局 ledger 保存在私有 custody。

本轮未修改 ref。Root 负责发布。原失败、未知对账与本次正常完成分别保留。
