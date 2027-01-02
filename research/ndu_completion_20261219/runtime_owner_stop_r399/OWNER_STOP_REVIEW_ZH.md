# Machine32 原结果传输阻塞：SSH owner 固定源码审查

## 结论

本次两条正常文件读取均返回 `direct SSH owner stopped; no automatic replacement`。它们没有进入远端文件读取，因此不证明文件不存在。原 Machine32 ROG v2 的 H0、完整 stdout 519 B / stderr 0 B 和 worker PASS 保持有效；原只读 collector 的启动响应未知仍单独保留，不能据此认定它没启动或已经停止。

固定仓库版本 `TrillionniumFoundation/hepta-runtime@837d0b1b78c1230b6953dcc6a35a738799961df7` 中，direct owner 一旦停止没有公开的同进程 reset/restart/reconcile 入口。`OnceLock` 保留原 proxy / child custody，`FROZEN` 只从 false 置 true。重新调用 start 仍经过原 shared，不产生替代 owner。本审查未改守卫、配置、权限；未发 SSH、kill/restart、cancel、任何模型或新的 H 请求。

## 已全文审读与证据边界

全文审读：`src/mcp/runtime/ssh_direct.rs` 700 行、`ssh.rs` 812 行、`src/main.rs` 434 行、`runtime/mod.rs` 103 行、`health.rs` 全文。
相关明确范围：`ssh_observation_pool.rs` 1–306 的创建、停止、单实例和 capture 准入；`ssh_direct_tests.rs` 479–635 的 unwind / join / uncertain-wait / caller-runtime / freeze 案例；`request_async.rs` 的三操作公开入口和 dispatch。其余取回的完整源只作归档，不计为全文行为接受。测试只读，未执行。

Git 返回的完整源均重新计算 UTF-8 字节、SHA256 和 Git blob OID；原响应/请求保留。此为固定源码的机制判断，**尚缺本次 MCP controller 的实际二进制/commit 绑定和运行期首个故障记录**，不能把某一潜在触发点断言为本次实际根因。仓库另有 `hia/src/mcp/runtime/ssh_direct.rs` 同名报错实现，未据它替代本次指定 `src/` 版本；实际部署入口需由原安装回执确认。

## 精确报错分支

`ssh_direct::shared()`：
1. 首次读 FROZEN=true 时直接返回 `direct SSH admission frozen`。
2. 随后取既有 DIRECT；启动失败另有 `owner startup failed`。
3. 再次读 FROZEN 或 core.stop；任一已停止则 core.freeze 并返回本次观察的 `owner stopped; no automatic replacement`。
4. 只有通过该分支才可排队和派发该调用的 SSH child。

因此这两次 file_info 在该实现下未提交自己的新 SSH child。这个结论不追溯改变此前 collector 的 UNKNOWN。若多次相同报错确属同一 controller、同一实现和连续生命周期，则更支持 core.stop 已取消而 FROZEN 在入口仍 false；单次报错仍允许两次 FROZEN 读取之间发生并发 freeze，不能仅据报错锁定触发者。

## 全部实际生产停止来源

| 来源 | 固定源码位置与作用 | 对本次可推断范围 |
| --- | --- | --- |
| 显式 freeze、Guard Drop、Guard.shutdown | direct 648–670；FROZEN 永久置 true，取消 core.stop | 没有实际调用日志，不能认定发生 |
| child registry poison、sequence 耗尽 | direct 193–203 | 有代码路径，没实际证据 |
| release 时未确认 reap、registry poison、identity 不符 | direct 288–305 | 保留原 child custody，不虚构退出 |
| 请求错误后 stop_and_reap 失败 | direct 349–356 | 取消全局 core.stop；这是超时/取消升级为 owner 停止的一条路径，但未证明本次走此路径 |
| 子任务 panic | direct 367–375 | 停止 owner、进入收尾 |
| owner 线程返回或 unwind | direct 58–63、470–501 | StopOnDrop / core.freeze；不能自动替换 |
| 正常 shutdown / drain | direct 396–424、573–629 | 原线程 join receipt 保留；是收尾，不是重新开放 |

普通调用者取消或 deadline 失效本身不必永久停止 owner：capture 在原 child 成功 stop_and_reap、release 后可返回原错误而保持 owner。只有不完整清理等路径才取消全局 stop。不能从最早 MCP timeout 直接推断全局停止原因，更不能据此判断远端 durable job 是否运行。

stop_and_reap 只持有原 Child，禁止在 wait_failed 时再信号；3 秒 cleanup deadline 不因后续等待重置。unconfirmed-wait 测试明确要求后续 capture 拒绝、失败 shutdown 不能变成功。测试中的手动清理是 fixture 钩子，不是生产恢复 API。

## 为什么 host_health 可以成功

`health.rs` 构造固定 `hepta-host-health-v1` challenge，使用已配置 SSH/host-key 策略，却直接在自己的 probe 中 spawn bounded child；它不调用 `direct::shared()`。因此 authenticated/reachable/healthy 仅证明该固定探测的 SSH 往返，不能证明 direct owner 可接新文件/状态读取，也不会恢复 direct owner。

`/healthz` 仅返回固定 ok；`/readyz` 仅检查 audit group-commit ready。二者也没有 direct owner 状态检查。不调用这些接口当成恢复证明。

## observation pool 与 async 工具不是恢复通道

observation pool 是启动时明确选择的独立 owner。POOL 为 OnceLock，requested 不因失败消失；healthy=false 或 stop=true 时明确拒绝，不能 fallback/retry。file-observation opt-in 由启动参数固定，不能运行期改配置替代已失败 owner。当前报错来自 direct 分支，不能据它推断 pool 已配置或可用。

普通 request_start 仅允许 host_list、host_health、effective_config；request_result 只保留这三类受限成功 DTO，并不保存任意 process_start 的结果。request_archive 保存无参数/输出的 dispatch 元数据，不能用它恢复 collector 全响应或文件。operation_start 若新建只读 operation，仍调用原相同读取路径，不能恢复停止的 direct owner。本轮未调用这些接口。

## 正式生命周期与缺口

main 在开始服务前创建 direct guard，服务退出后 join 原 direct 与 observation owners；runtime::shutdown_request_scoped 冻结 request/operation/transport，保留远端 durable jobs。源码明确 durable jobs 可在 controller 新生命周期下按原身份查询，但这不是公开 tool 的 restart 按钮，也不是对未知工作负载重发的授权。

本次明确没有执行 controller restart、重新配置 pool、直接 SSH、旧 process_start 重放或替代 collector。原 owner 的未确认 child custody 不能由一句健康检查抹去。若由其正式运维生命周期另行恢复 controller，最低接合义务为：原 controller/安装身份、原停止/原 child join 结果、未确认事项清单和新 controller 身份全部保留；保持相同 policy/credential/host/job/digest/path；恢复后仅先读原 job 和原 artifact。缺这些事实时维持 UNKNOWN。

最小后继工程需求首先是**无副作用 owner 状态可观测性**，而非 unfreeze：在首个 stop 位置记录 cause enum、原 request/child 序号、cleanup deadline、wait/reap/registry 状态和首错；在本地只读接口返回 stopped/frozen/原 join receipt/未确认数量。禁止返回任意 payload、credentials 或 caller-selected PID，也不得接受 reset/replace 操作。本轮未写/安装此补丁。现有固定源码没有该可用工具，无法通过现有 H 返回精确缺失的首个 stop errno/栈。

## 保存数据核验的继续条件

已从 Library 原版本0 `MACHINE_MIX_V3_SOURCE_AND_INPUTS.zip` 恢复四个非checkpoint输入，并逐件匹配本次实际 RUN_FREEZE 的 pins；0 Tensor 读取/0模型。原源码、五份控制文件、H0 完整回执都已恢复。尚待原23文件全字，尤其 RESULT00 的 1,654,356 B、RAW 四个非空 part、原 SOURCE，以及12个真实空 suffix 的读取回执。不能以自己创建空文件冒充远端已读取。

传输恢复后，继续同路径/version/offset逐页接合，或若原 collector 获得真实终态，则只收它的原归档；均不重跑科学。独立 verifier 对 saved words、12风险点和带符号 H 增益只做 stdlib 后处理，未取得原字之前不输出数值接受。
