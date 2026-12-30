# hybrid exact v1r1：两项来源／关闭修复

本版本是独立 `ndu-hybrid-jump-exact-29c21622-v1r1`，远端根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-hybrid-jump-exact-29c21622-v1r1`。旧 efb491 包、原 HOLD peer 和全部历史原件保持原字。修订只响应完整独立报告 `98883589d3b93f8c328a7366ad2bbdc2aca51701fa1be60fb714eca6a491f43b` 的 HJ-B01 与 HJ-B02。

本版本仍是 SOURCE_ONLY。作者未导入／运行候选、reader、数学、项目、H、云或 Git；root 批准标志为 false，producer/saved/最终 actual 为 null。下述是源码推导和待执行拒绝合同，不是信号或保存消费者实际通过。

## 1. 数学与预算保持

八个数学文件 `hj_words/hj_solver/hj_producer` 与 `hjr_words/hjr_support/hjr_relations/hjr_negative/hjr_main` 逐字继承；`inputs/FIXED_CASES.json`、`PROOF_ZH.md`、`schemas/RESULT_CONTRACT.json` 和完整成功文件集合逐字继承。仍为 16 案例×4 个 h、145 个 producer 根、16 个完整非 no-op 负例，saved 构根 0。

两个独立 H 角色保持 work 120s、close 至多 60s、自入口 absolute 180s、CPU 90/120s、AS 256MiB、FSIZE 48MiB、NOFILE 64、CORE 0、单 CPU、nice≥15；H timeout 210s、memory 512MiB。成功 producer/saved ZIP 仍为 45/34 成员，raw 非退款 40MiB 与 ZIP 48MiB 帽不变。所有新来源读取也受这些原时限与内存帽，不增加额度。

接口 schema 保持 `.v1`；唯一新执行身份由新 key、固定绝对 source root、完整新 manifest 和完整源码 ZIP 共同确定。相同数学 schema 不授权接受旧 source 或旧 actual。

## 2. HJ-B01：单一完整关闭状态

旧代码先写 `closing=True` 再写 `close_end`，两个赋值之间的 SIGALRM/SIGXCPU 可观察到 `None`。新代码在安装工作 signal handler 前创建 `close_state=(False,absolute_end)`。二元组的两个分量始终有定义；只有 `begin_close` 会将它替换为：

```python
now = time.monotonic_ns()
self.close_state = (
    True,
    min(self.close_state[1], self.absolute_end, now + 60_000_000_000),
)
```

完整 tuple 先构造，属性一次发布，随后才安装两个 `os._exit(124)` handler 和剩余期限的 timer。`work` 读 tuple 的关闭位；`preserve` 一次解包完整 tuple。不存在“已关闭而截止未初始化”的可见状态。

### 不延长的纸面论证

设第一次发布关闭 tuple 所用的采样时刻为 t0，A 为 entry+180s；该次原子状态转换就是本控制器的关闭起点。采样不晚于发布，所以首次保存截止 E0=min(A,t0+60s) 不晚于“首次关闭转换+60s”。一次无重入更新把截止变成 min(旧截止,A,t+60s)，所以只缩短。若外层在发布前被工作信号重入，外层采样 t≤内层采样 t′，函数 min(A,t+60s) 随 t 非减。因此即使外层在嵌套调用后继续执行，其已算出的截止也不会大于嵌套调用按相同旧状态算出的截止；已存在的更早截止继续被 min 保留。多层重入逐层使用同一顺序关系。实际上 `work_alarm` 在完成保护后会抛异常，不会继续原数学路径。尚未发布的局部采样不是已经建立的关闭截止；任何已经发布的截止都不允许刷新。

发布前任意观察仍看到 `(False,A)` 或另一个完整 tuple；发布后看到 `(True,E)` 且 E≤min(A,t0+60s)。切换两个 handler 的中间仍可能触发旧工作 handler，但它只能再进入上述完整状态逻辑。切换后的信号可以更早硬退出，不会许可更多工作。普通异常在格式化错误和错误 I/O 之前同样调用 `begin_close`；finally 不能重新给予 60s。

此论证针对当前单线程 Python 主线程 signal 路径；源码不引入线程，不向未审的跨线程调用提供原子事务保证。timer 以 `deadline−monotonic_ns()` 重新计算剩余量，保存门也持续核同一截止。它不是对操作系统无限调度延迟的实时调度定理；硬终止仅保证此前已完成的耐久前缀和平台日志，最终 ZIP/report/receipt 可能缺失。原 CPU/H 外层继续存在，没有用它们替代内部关闭状态修复。

## 3. HJ-B02：两角色原件的完整连接

`hj_origin.producer_input_snapshots` 先保留 before/after 原字相等门，再解析并要求恰好 `root_review`、`source_archive` 两个角色。每角色严格只有五字段：

| 字段 | 必须满足 |
|---|---|
| path | 新任务的固定绝对路径，与原 REQUEST descriptor 精确同字 |
| cap | 严格 int；review 65536、source ZIP 2097152 |
| pin | 恰 `{bytes,sha256}`，严格类型，完整归档原字和当前原字的真实 pin |
| token | 恰 8 个非负严格 int；regular file、当前 owner、nlink1、size等于原字长度；完整 token 与当前稳定读取同字 |
| streaming_archive | 严格 false；不能用0或空值替代 |

REQUEST 的两个 descriptor 必须是完整 `{path,bytes,sha256}`，不能只抽取两项后忽略额外字段。当前 source ZIP 复用本次 saved 入口已经完整读取、登记的 `source_raw` 和 `inputs['source_archive']`；另从 producer archive 完整读出同一成员并逐字比较，既不只信标签，也不另造 source。

producer review 增加一个固定路径的当前读取角色 `producer_root_review_current`：经原 `get_original` 完整读 64KiB 上限，加入本次 inputs，完整原字须等于 producer 归档中的 `ROOT_REVIEW.original.json`。现有 finally 输入关闭环会在数学完成或失败后重新读取这件原字，并核 pin/token 不变。新 role 没有改变 producer REQUEST 的角色，也没有增加外部待填 pin：路径和 pin 来自已严格核验的 producer 原 REQUEST。

producer 的两个历史 snapshot record 须逐字段等于这些本次实际读取 record，因此连接了 producer before、producer after、原 REQUEST、归档原字、本次当前文件及本次关闭读回。修改当前 producer review 或重新创建同字文件但改变 token 均会拒绝，不能用新 root flag 覆盖该门。

PROCESS 的 `source_manifest` 现显式等于唯一已审 manifest SHA。原 source-before/after/current、完整45成员、report、receipt、H normal/start/status/logs、root collection、数学记录和16拒绝门全部保留。

## 4. 新增读取与保全预算

saved 的外部 inputs 从原10角色增为11角色：新增 producer review 当前原件一次 work 读取≤65536B，以及同一原件一次 close 读取≤65536B。新增当前文件读取合计≤131072B，不延长 work/close 期限。

本次已经读入的当前 source ZIP 不再新增外部读取；为完整 byte equality，额外从原 producer ZIP 读其 `SOURCE_ORIGINALS.zip` 成员一次≤2MiB，受原 archive pin、成员 cap、CRC、EOF、work gate 约束。比较时最多暂存这一个新 member 的完整 bytes，随后释放；不 materialize 全 producer archive。两份 snapshot 的解析及 pin/token比较受原2MiB JSON上限，原始快照与 parent review 本来就进入 saved ZIP，因此不新增输出成员。数学和全部 raw/ZIP/RAM/CPU 帽保持原值。

任何读取／关闭失败仍使整体失败，不能只凭内部 RESULT.passed 接纳。完整新 normals 仍需要 root 真实填 producer 当前原件和 root review；作者没有签发这些实际资格。

## 5. 保存来源与后续验证

本包保留父 manifest、两个被修的原源码、完整 peer 报告与 FINDINGS；delivery 另有完整父源码 ZIP 和完整 peer ZIP，可还原全部旧字节。`EFB491_TO_V1R1.patch` 与 `PARENT_DELTA_COMPLETE.json` 列全部差分，不能把旧 HOLD 改写成旧版通过。

`REVISION_FAULT_CONTRACT.json` 是计划未执行的窄故障检查。它覆盖单一关闭状态的发布边界、重复关闭、不允许继续数学，以及缺角色／错字段／错类型／错当前文件／错 PROCESS source 的拒绝。此合同不替换原16数学负例，不冒称本地测试或 OS 信号已经通过。
