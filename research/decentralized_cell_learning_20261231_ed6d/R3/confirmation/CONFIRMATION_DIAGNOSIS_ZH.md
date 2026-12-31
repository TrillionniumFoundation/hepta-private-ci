# 16 worker / 原始 4 秒确认窗口：已有 CI 证据的独立复核

## 结论

已定位实际拒绝发生在独立客户端的 History 回放阶段。两条压力 lane 都收到全部 7 个提交 ACK，且已记录的 History 网络调用都在原窗口内返回；随后独立回放返回 `PUBLIC_REQUEST_DEADLINE`，最后的 `verifier.confirmation(...)` 根本没有被调用。这里不能将 ACK、成功取到页面、部分区块已经持久化，记成业务交易已独立确认。

旧派生文件 `ci_confirmation_diagnosis.json` 的 `independent_page_replay` 为 `{}`，但是原 ZIP 已有完整的 `independent_history_page_replay` 数组。这是派生诊断漏读了已有证据，不是原实验没有留下回放 trace。本次新增严格只读提取器，补齐这部分读回；没有修改已经冻结的 V31 包，没有启动新压力实验，也没有放宽 4 秒窗口。

## 来源与执行身份

输入是原有 `ci_enabled.zip`、`ci_disabled.zip`。两份 `source.json` 与 `source-after.json` 一致，测试提交都是 `f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`，tree 为 `6b477441670820c5623ecda432df8595e67f5286`。两份内嵌 harness 的 SHA-256 均为 `3e7910f9a61f23fe6cc99597980c6e4e23f693623b2da52aac0d7cfbb099fc38`。

另只读比较了固定后继 `720d318ed183b0fd8cc5da7d19731a9f8021a954` 的 harness、`ingress.rs`、`ingress/history_import.rs` 和 `host_kernel_parent.rs`；这四个文件的 Git blob 与原测试提交逐项相同。具体 URL 与 blob 在 `source_correspondence.json`。这项比较不代表已经在 720d318 上运行本实验。

## 时间线

下面所有时刻都相对各自 phase 的原始 traffic epoch，单位为秒；每个 phase 的截止时间仍为 4.000000000 秒。

| Lane / phase | 业务开始 | 最后提交 ACK | 成功回放页 / 返回页面 | 最后回放返回 | 原窗口内确认 |
|---|---:|---:|---:|---:|---|
| enabled / baseline | 0.000157 | 0.267003 | 7 / 7 | 1.889275 | 是，最终观察约 1.890440 |
| enabled / pressure | 0.086585 | 1.494305 | 2 / 3 | 4.086691 | 否 |
| disabled / baseline | 0.000152 | 0.195055 | 7 / 7 | 2.701541 | 是，最终观察约 2.702425 |
| disabled / pressure | 0.007070 | 0.799319 | 4 / 5 | 4.000590 | 否 |

压力 phase 的逐页记录如下。成功页面均只有一个提供的 packet；页面返回和完整本地回放是两个独立步骤。

| Lane | 页序号 | History 返回 | 回放开始 | 回放结束 | 回放结果 |
|---|---:|---:|---:|---:|---|
| enabled | 1 | 1.588466 | 1.588488 | 2.589616 | 成功 |
| enabled | 2 | 2.685221 | 2.685261 | 3.288335 | 成功 |
| enabled | 3 | 3.386901 | 3.387170 | 4.086691 | `PUBLIC_REQUEST_DEADLINE` |
| disabled | 1 | 0.890986 | 0.891003 | 1.798698 | 成功 |
| disabled | 2 | 1.802080 | 1.802092 | 2.495513 | 成功 |
| disabled | 3 | 2.505840 | 2.505853 | 3.202842 | 成功 |
| disabled | 4 | 3.291421 | 3.291438 | 3.992556 | 成功 |
| disabled | 5 | 3.994582 | 3.994592 | 4.000590 | `PUBLIC_REQUEST_DEADLINE` |

enabled 的第三页更具体：packet 级 `work`、`admission`、`commit` 和 `history_import` 均记录成功，随后 page 级 `history_epoch_close` 耗时约 95.664 ms，page 级 `history_import` 最终以 deadline 失败。这支持“已有部分持久化进展，但未获得按时向外返回的成功页面”，不能把它改成确认。disabled 的第五页在 packet 级 `work` 阶段即记录 deadline 失败。

原源码把同一绝对 `end` 传给提交、History、独立回放；CPU reserve 等待、settlement、epoch cleanup 和最终外层返回都保留原截止时间。deadline 检查拒绝晚成功是这里实际生效的边界，不应为了让测试通过而延长它。

## 排队和成本能定位到哪一层

两个压力 phase 的 History RPC 累积 wall time 分别约 287.363 ms、195.268 ms；页面本地回放累积 wall time 分别约 2.303723 s、3.005221 s。整个“独立回放与最终确认”计时区域分别约 2.592523 s、3.201251 s，其中也包括 History 网络调用和诊断开销。因此不能把这些父子区间再相加；但可以确认回放占据了主要剩余路径。

服务侧确有排队。与第一笔业务 hello-claimed body digest 唯一匹配的 enabled 请求有 98.385 ms grant wait、7.239 ms paid task queue wait；disabled 对应请求有 3.794 ms grant wait、95.814 ms paid task queue wait。所有 7 个成功 submit 记录的 paid queue wait 总和分别约 18.897 ms、101.426 ms。不能把某个队列字段直接解释成全部延迟；握手、调度、验证、commit 和客户侧回放还有其他跨度。

独立客户端第一页面的原 CPU account reserve 也留下了具体等待证据：enabled 有 112 次预算拒绝后获准，reserve attribution 区间为 398.797 ms；disabled 有 156 次拒绝，区间为 399.410 ms。原生 page `cpu_wait` 的外层计时与这里的更内层 reserve 归因不是同一范围，不能混用或相加。

固定 systemd parent 的实读设置为 `CPUQuotaPerSecUSec=250ms`、`CPUQuotaPeriodUSec=100ms`，即平均 0.25 个 CPU 的配额。现有 kernel 观察已经绑定相同 parent 且标记 qualification 成功。第一压力页的 packet `work` 区间中，enabled 记录 4 个 period、4 次 throttled；disabled 记录 5 个 period、5 次 throttled。这是原始配额下发生 throttling 的直接证据，不是逐线程的耗时分摊或单一根因证明。

Host checkpoint 的数量和 phase bucket 也已存在，不必重新索要：第一压力页分别记录 1277、1322 次 checkpoint，其中各有 1099 次归入 `work`。`KernelBudget::checked_parent` 每次都重新观察 boot、当前目录 identity、调用线程的 cgroup membership 和当前五项 limits。Host CPU 汇总包含各实际调用线程的这些区间，native phase CPU 只计 importer caller，二者范围不同。不能用一个除以另一个声称完整 CPU 占比，也不能删掉 fresh checks 或把旧成功缓存成当前 Host 授权。

enabled 压力 phase 的全进程成本为 1.093359186 s CPU / 4.447036241 s wall；它包括 setup、service/worker join 和状态读回。采样点不恰好落在 traffic epoch 和原始 4 秒终点，故仍不能填充 `exact_original_window_cpu_ns`。disabled 没有启用这份可选全进程记录。能耗、物理网络字节和真实可归属成本也没有由这些计数补齐。两条未配对、各一次的运行不能证明开关该诊断造成了多少性能变化。

## 最小修正及剩余证据

已具体修正的是独立诊断的漏读：`extract_confirmation_timeline.py` 必须读取真实字段 `independent_history_page_replay`，保留每页失败、最终确认是否调用、clock scope、CPU scope 和 nested 标志；缺字段直接报错。它已在两份原 ZIP 上实跑，额外检查了缺字段拒绝、原 source identity、ACK 数、2 / 4 个成功压力页面和两次 deadline。输出在 `confirmation_timeline.json`、检查记录在 `extractor_validation.json`。这只是新增读回材料，冻结包原字节保持不变。

没有找到可以据此直接宣称闭合确认 blocker 的生产源码修复。下一步若要提出性能修改，需要的不是重复同一个压力实验来凑时长，而是：

1. 在同一原窗口内，以真实 TID 与 request/phase 关联 runnable、on-CPU、throttled 和等待区间，区分固定全局配额争用与本地等待。已有 aggregate parent counters 不提供这个逐线程分解。
2. 精确绑定 traffic epoch 与 4 秒终点的 process/cgroup 成本采样，同时单列 setup、cleanup、记录写入成本；需要完整物理成本时，再补实际能耗和物理字节证据。
3. 对任何改变实现的候选，只允许在原 deadline、parent 配额、worker envelope、packet 序列和独立 verifier 不变的条件下验证，并保留所有 expiry/resource 负例。必须真实进入最终确认并按时返回，才能关闭这一目标；当前记录还没有做到。

本复核只覆盖既有功能执行、调度、资源记账和确认读回，不研究或修改密码算法及其安全性。
