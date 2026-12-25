# H12 → 真实 MEM → 下一 H12：首次有限闭环资格

本片在固定 Q=2、L=2048、γ=1/2、λ=1/100、h=2/1/0 三阶段内，完成实际公开 HIA slot 输出到原 CJ04 MEM owner 的顺序接入。下一 H12 的实际 first/latest 状态只来自前一次真实、持久化、重新见证的 MEM receipt。新增内容仅为 Rust 研究例子及独立 Python bridge；生产 Agentd、CJ04 编码、旧核和默认 HIA 安装未改。

Rust 1.96.0 下，新增 example 的 `just test` 实际 4/4 PASS、0 skipped；普通例子构建成功。7 个 Rust 源和锁文件在测试、构建前后不变。唯一科学执行 job `1a2a3a00847-d253-14129` 确认 exit 0，资格耗时 60.333 秒。原 `RESULT.json` 和不重新执行规划器/native 的字面 artifact checker 均 PASS。

## 实际调用和结束状态

| 情景 | episode H12 f0 | MEM 原始完成 | MEM 父进程确认 | 决策提交数 | 结束 pending |
|---|---:|---:|---:|---:|---|
| positive | 3 | 13 | 13 | 3 | 否 |
| stale_owner | 1 | 2 | 2 | 0 | 否 |
| corrupt_mem | 1 | 3 | 3 | 0 | 是 |
| timeout_mem | 1 | 3 | 2 | 0 | 是 |
| timeout_planner | 1 | 2 | 2 | 0 | 否 |
| expire_after_commit | 1 | 7 | 7 | 1 | 否 |

每行 MEM 都包含该独立 owner 的 2 次真实 setup READ。另有 slot 激活所需 2 次 H12 f0 和 2 次 Core VM，因此总计 **40 次实际 f0、2 次 VM、6 次纯 clock probe**。Rust 到 Python 的直接子进程 IPC 为 44 次；这个数不代表全部内部进程或 CPU 指令。原件另记父/子进程 CPU、dispatch/native wall 时间。

正常路径实际选择 `WRITE → HOLD → RESET`，决策 MEM 调用为 5/2/4，三个阶段的实际记忆误差均为 0。协议声明的三阶段折扣目标为 7/500；setup、H12、激活和故障诊断成本另列，不能把这个值称为包含全部运行开销的收益。

`timeout_mem` 有一份真实原生输出已完成并保存，却没有交付给父进程。父进程仍将原请求结果记为未知并保留 pending。`timeout_planner` 也保留原父回复未知，原 H12 结果、lease 终止和释放记录另存。原件能够核清实际调用数，不赋予重派或把未知结果改成 HOLD 的权限；本次没有重派。

`expire_after_commit` 在真实 WRITE 提交后越过原 deadline，返回 `FAIL: original host deadline expired`。已提交 revision 为 2，checkpoint/receipt 持续存在，5 次决策 MEM 加 2 次 setup 全计入。冷恢复仍得到同一状态和两份 receipt，新增 native 为 0。**超时不是回滚。**普通 fsync/commit 不具备硬实时保证。

6 个 owner 均由另一真实进程冷打开，执行器路径被设为不存在；journal/witness 字节保持不变，新增 native 为 0。最终公开 slot 活跃 lease 为 0。进程组检查和 service release 仅约束本固定实现，不证明任意脱离进程组的外部设备均已停止。

## 身份与原件

基线：`ef28ec33229ae57aeae60a04e986197756711277`。
冻结 27 源清单 SHA256：`b482b7236fd64e5bf858102f8feef21914589ddc5403a1c1f78a7d8a8e152da6`。
普通 ELF：18,183,000 B，SHA256 `8c8e8973cfee6171b94be84be1c9d3807e17545cdaef9a4f3b9b54a00d1d563a`。

`ORIGINAL_EVIDENCE_V1.tar.gz` 为 12,421,199 B，SHA256 `9219b656c268c8419ac245f1977dc5ec7efd4e7742a12f6a54f75fe2052c6d51`。2,051 个成员已逐字节核验，含完整普通 ELF、27 候选源、22 旧引用源、431 direct compiler 源/资源，以及全部原始命令、lease、IPC、journal、witness、material、receipt。483 个执行期源身份条目在开始/结束完全相同。封存未新增 Rust 测试、VM 或 native。

## 结论边界

H12 保留公开 direct compiler 的三借用完整 u64 返回接口；MEM 保留原 B3 产物独立 u32、68/88/68 ABI。默认 scalar 服务未改变。旧 MEM B3 来源补证见 `REFERENCE_PINS.json` 所引原 BUILD、RECOVERY 和原包。

这里只证明一个预先构造的有限 episode 和五组预登记故障的因果链、拒绝与冷恢复。不证明 H2 策略优势、一般模型成立、生产 scorer/default provider 部署、跨 HIA/owner 原子事务或 RSI。没有新 D/E 和训练。最终格式化文件与原资格字节的关系单列于发布格式记录；格式化后不重跑科学资格或 Rust 测试。
