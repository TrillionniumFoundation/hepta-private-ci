# 持久 MEM owner v2：修复 pending 状态观测丢失并真实再验

日期：2026-12-21。结果：**单行观测修复通过真实四进程再验与本地独立复核。**

v1 的 `pending_cold` helper 返回 `status=<owner status 对象>`，随后主函数用阶段结果 `status="PASS"` 覆盖同一字段。原 owner 状态、数据库和断言没有丢失，但最终 JSON 无法直接读取这个对象。v2 仅把 helper 字段改成 `owner_status`，保留顶层阶段 `status="PASS"`。[SOURCE_DELTA.json](execution_owner_v2/SOURCE_DELTA.json) 与 [OWNER_STATUS_FIX.diff](execution_owner_v2/OWNER_STATUS_FIX.diff) 记录完整差异。

```diff
- return dict(rejected=rejected, status=status, attempts=...
+ return dict(rejected=rejected, owner_status=status, attempts=...
```

## 1. 源码与版本范围

执行输入仍为原来的 116 个路径。**115 份字节完全不变，只有 `verify_owner.py` 的这一字段增加六个字节。** runtime、component、population 路由、原 owner、独立 checker、所有 native 数值源及已验 HIA 库完全未变。没有增加 HIA 测试案例，没有重新编译数值库，没有调整状态或拒绝行为。

| 版本 | harness 大小 | SHA256 |
|---|---:|---|
| v1 | 12,023 bytes | `60b9c262aeb76283e5123a65c3c67689a5c7aef1edeeb608a07f8279edba1d4d` |
| v2 | 12,029 bytes | `e453cdaf43f64697a08a8982bad41f32e03618f6423c21a691fec96934112941` |

本轮受测版本保存为 [source_snapshot/verify_owner.py](execution_owner_v2/source_snapshot/verify_owner.py)，在 ROG v2 workspace 的原 canonical 路径中投影执行。root 可串行集成这个已实测的单行修正；此前 v1 的源码、归档、数据库、日志和报告保持原样。v1 先前“116 份当前源匹配”的结论属于其验证时点；canonical 集成 v2 后，版本比较口径应为 **115/116 不变、1/116 为明确修复**，不能继续称全部源与 v1 相同。

原 HIA 库仍为 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`，路径为 `/home/qian-qi/hepta-cell-8250-mem-v2/build/libcell_persistent_register_q24.so`。执行前后均核对该库摘要。

## 2. 新目录、新数据库的真实四阶段

本次通过 `h.process_start` 执行固定 [RUN_V2.py](execution_owner_v2/RUN_V2.py)，job 为 `1a2992ec224-d253-4287`，真实终态 `succeeded / exit 0`。运行记录见 [RUNTIME_JOB.json](execution_owner_v2/RUNTIME_JOB.json)。

独立新目录为 `/home/qian-qi/hepta-cell-8250-memory-owner-v2`。runner 拒绝覆盖已有目录，从 v1 的固定输入复制 116 份源，仅应用上述替换；`live` 创建全新数据库，后续阶段只打开该 v2 数据库。没有复制 v1 的 owner 数据作为新实验状态。[EXECUTION.json](execution_owner_v2/EXECUTION.json) 保存实际命令、独立 PID、退出码和日志。

| 阶段 | PID | 实际退出码 | 新增 HIA 调用 |
|---|---:|---:|---:|
| live | 2741000 | 0 | 10 |
| cold | 2741032 | 0 | 2 |
| pending-kill | 2741086 | 79，符合预定 | 1 |
| pending-cold | 2741128 | 0 | 0 |
| 原只读 checker | 2741160 | 0 | 0 |

四阶段与 v1 使用同一测试流程：提交、恢复、回执重放、陈旧请求拒绝、RESET、新 cue、原 checkpoint restore，以及真实 f0 返回后的提交前退出。79 是保留的预定故障注入退出码。结果见 [RUN_RESULT.json](execution_owner_v2/RUN_RESULT.json)。

## 3. owner_status 现已直接保留在原 JSON

[pending-cold.json](execution_owner_v2/pending-cold.json) 的相关字段节选如下；完整 identity 同样保存在该原始文件中：

```json
{
  "status": "PASS",
  "owner_status": {
    "epoch": 0,
    "sequence": 0,
    "remaining_work_units": 9992,
    "pending": ["pending:first"],
    "budget_halt": null
  },
  "native_calls": 0
}
```

远端随后只读查询原 SQLite 行，逐字段核对包含完整 identity 的 `owner_status`，没有调用 owner 或 native。其结果为 [OWNER_STATUS_CHECK.json](execution_owner_v2/OWNER_STATUS_CHECK.json)。下载后在 `/tmp` 中使用原字节的只读副本独立核对，得到的 [LOCAL_OWNER_STATUS_CHECK.json](execution_owner_v2/LOCAL_OWNER_STATUS_CHECK.json) 与远端结果**逐字节相同**。

因此新增字段是原 helper 当时取得的 owner 对象，没有通过事后改写原 JSON 填入结果。顶层阶段成功状态与内层 owner 状态现在同时可读。

## 4. 完整归档和独立复核

| 项目 | 实际结果 |
|---|---|
| 完整原始归档 | [HIA_MEM_OWNER_EVIDENCE_V2.tar.xz](HIA_MEM_OWNER_EVIDENCE_V2.tar.xz) |
| 大小 | 248,248 bytes |
| SHA256 | `7f8270e456d0858ecb88a7dc21b1d4ab6e750ef5baa9c1df8bd7bd07a5df562d` |
| 成员 | 147 个普通文件：146 个清单成员，加清单自身 |
| 逐成员核对 | 146 项 size/SHA 全部匹配，无缺失、额外、重复或特殊类型成员 |
| 源码核对 | 同 116 个路径，115 份不变，1 份严格等于预定单行替换 |
| 本地原 checker | exit 0，与远端输出逐字节相同 |
| 本地 owner_status 核对 | 与原数据库一致，与远端核对文件逐字节相同 |

下载分四块，固定同一 remote version 并分别核对块 SHA；完整文件保持原样，未重打包。[DOWNLOAD_RECEIPTS.json](execution_owner_v2/DOWNLOAD_RECEIPTS.json) 保留传输元数据。[ARCHIVE_VALIDATION.json](execution_owner_v2/ARCHIVE_VALIDATION.json) 包含逐项结果，实际使用的程序为 [VALIDATE_ARCHIVE.py](execution_owner_v2/VALIDATE_ARCHIVE.py)。解包副本位于 `/tmp/hepta_mem_owner_82501886f443_v2`，检查前后所有证据字节不变。

两端原 checker 均确认 **15 条 committed intent、12 次已提交 native 调用，以及 1 次真实 native 完成但无 committed receipt 的调用**。pending 的原始执行成本仍为 unknown；状态、reservation 与禁止重跑语义没有改变。[LOCAL_INDEPENDENT_CHECK.json](execution_owner_v2/LOCAL_INDEPENDENT_CHECK.json) 和 [INDEPENDENT_CHECK.json](execution_owner_v2/INDEPENDENT_CHECK.json) 保留完全相同的结果。

远端 runner 在执行前后重新核对 v1 的 140 个清单文件、清单自身和完整归档，共 **142 份原件**，确认 v1 workspace、数据库、日志、报告和归档没有改变；见 [PREDECESSOR_REVALIDATION.json](execution_owner_v2/PREDECESSOR_REVALIDATION.json)。本地也核对了 v1 完整归档、原报告、原 harness 和关键验证结果的固定摘要；见 [V1_LOCAL_PRESERVATION.json](execution_owner_v2/V1_LOCAL_PRESERVATION.json)。

## 5. 本轮关闭的缺口

已关闭的是 pending owner 对象被阶段 `status` 覆盖的具体观测缺口。四个原流程真实再验、原 checker 和直接字段核对均通过，且版本差异只有这一返回字段。

新增 `owner_status` 是状态观测，不是原 native 结果的 durable readback。call 后 commit 前的未知执行结果仍按原合同保留 pending，未自动重跑。本轮没有扩大生命周期能力、训练策略、生产采用或 RSI 的主张。
