# 实际 owner-fit 工作回执第二阶段：独立静审

结论：PASS_STATIC_WITH_ENGINEERING_RUN_PENDING；未发现本阶段源码/成本口径阻断。
只做原文阅读、文本逆差与文件摘要，没有 AST、编译、import、测试、H 或 ref 操作。
本结论不覆盖完整 CellUpdatePort、内存计量、生产发布或新自然任务效果。

## 1. 精确身份与范围

基线为 2bc2d45fb1d138c76a51160e2e8d8b911242f66b；原 numeric 工程门与旧已执行结果不被本阶段覆盖。

| 文件 | Git blob |
|---|---|
| learned.rs | bb394b1c32311e52a813fd22705c175f2b1db61a |
| learned_strict.rs | 965b646536fd0b74d18666b401b4c482d834072d |
| learned_progress.rs | 44d332370867038303960008d148ac8030388e10 |
| owner_terminal_observed.rs | 51b42dca2ca29c70a583771f74d7c093d2e61302 |
| owner_terminal_observed_tests.rs | ab917b8831868d45c0ddaa8d61540275da055b87 |
| owner_terminal.rs | 52f862f75510273f3e41a4b63f30228102548b5d |
| lib.rs | b7388f706bc62a1095c0614a1b20b8c670fead20 |
| owner_terminal_joint_tests.rs | a2b4bb344d89213607039ea3e77afd901a659e11 |

实际纯文件核八件 81,143 B 及五前像的 SHA256/Git 均相符；独立重放五个旧源的完整 patch 后逐字等候选。
全文读新增 26+165+111 行、完整补丁与合同 a45f6dfdb764474eaecff80c58034b3ae83cf1b1。
原 learned/strict 547/195 行及 owner fixture 已在前阶段全文审；本次另完整读修改后的真实 sample/cell 循环和收尾路径。
SOURCE_IDENTITIES 78be6d854746ef1d0ea1fa2513121c6d1e3b0e07、PATCH 8baa1a658713b52dbdf133538ff691c231a05460 对应同一源集。

## 2. 实际进度与错误

新 tracked strict 入口重置私有进度，先保留原 duplicate-evidence 检查，再调用原核心；旧公开入口仍传 None。
样本 counter 在验证、group更新与 sample binding 全部完成后增加；cell counter 在验证、摘要和 cells.push 完成后增加。
这与稀疏 checkpoint 不同：失败时保留已经完成的精确 loop 单位，不把尝试但失败的当前单位计入。
原 qualified sample/grid 上限保证两个 u64 counter 不会溢出；新计数不改变排序、目标、round_ratio 或 artifact digest。
原 Result 原样保留，无法仅因完成量达到 required 就把后置 owner/deadline 失败变成成功。
私有 Attempt 无 caller artifact/cost 构造器；没有复跑拟合或以部分 artifact 掩盖失败。

## 3. 可验证成本与尚未观测的内存

required 是 checked N+S*A；同一 caller WorkControl 的取消/截止时间仍有效，不重置且不扩成跨调用累计扣额。
Instant 从真实入口开始，包含身份克隆、owner检查和fit直到原 Result 被捕获；不包含之前freeze及之后receipt发布。
elapsed_micros_ceil 向上取整并checked转u64；不要求实测Duration严格大于零。
计数不是 CPU 指令、所有分配或总工作；循环中途的未完成操作可能耗时但不增加完成单位。
peak_working_bytes 仍为私有 None，require_cell_update_memory 明确 MemoryUnobserved；没有把样本容量或RSS猜值填零。
普通 Err 可带工作回执；panic、allocator abort、强杀需要外层原件，不能声称此类型总能清账。

## 4. 四项测试的实质范围

两真实episode成功预期 (2,2)，完整artifact等原owner fit、ledger不变、generation/dataset一致且DENY_ALL。
只含abstain时，canonical顺序先完成该cell再遇read MissingCell，预期 (1,1)；测试同时比较原错误文本。
每action只有1样本而minimum2时，两样本已完成、首cell失败，预期 (2,0)。
短预算、预取消、真实correction后的owner拒绝都在fit loop之前，预期 (0,0)；不凭0计数声称0成本。
真实fixture/模块私有访问与原API签名相容；四项仍未编译执行，不声称已测试中途取消/OOM/时间耗尽。

## 5. Owner 与部署边界

fit前后保留当前owner重验，私有plan的generation/dataset/artifact身份原样带出。
回执不是签名或frontier/credit/mask权限；其字段也不是完整training-profile/update binding。
公开旧Candidate的其他构造路径并未因本新方法而被全局封闭。
因此该阶段是实际fit进度和普通失败观测的实质补齐，完整memory口径、CellDefinition参数映射及owner更新接线仍开放。
