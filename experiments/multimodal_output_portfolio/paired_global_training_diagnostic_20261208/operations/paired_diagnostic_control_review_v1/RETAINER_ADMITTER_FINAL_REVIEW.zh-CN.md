# Diagnostic 运行留存与原任务准入：独立最终静态审查

结论：所列最终源码未发现阻断首对原任务执行的静态问题。审查不代表实际云端任务、挂载、资源、科学结果或全部 18/8 队列已经通过；这些必须由原执行及原收取证据逐项取得。

## 1. 审查身份与范围

| 文件 | SHA-256 |
|---|---|
| `paired_diagnostic_retention_common_v1.py` | `eca1680085f26e6e14bd8f77f7a656b134b8896b9369b6ce7d017e5ca379bc49` |
| `retain_paired_diagnostic_kaggle_v1.py` | `7d6330d109e3a208b14f9304e856c499ce826a5459ab6985e9b5cece46a382a3` |
| `admit_paired_diagnostic_original_v1.py` | `b541416d01d49e2c5b45e23a243bf8cafecfa3bd6504f83ef6a6178d868d436e` |
| 原 transport primitives | `8a64e05f98ba9338271f31edff5caf336465a41672286c2a33af2315fe377ad5` |
| 原 execute/attempt ledger primitives | `1fbd0773198a30741c617144ecbe08c3a9d2e2eebc7d077976212905595014a0` |
| 已独立审过的 builder | `f9ff81e4e7c303cb988bf3638ac4560cfd404b54d02880e3cf930d4eb2bc938f` |

全文读取前三份代码；重新读取旧模块中实际复用的路径安全、完整导出、官方身份、原 execute 与只读历史函数。最后对 admitter 的 `4624273effa51cb07c13f81ae4feee70c53f7cbc11a167d516355b36eabf756f` → `b541416d…` 原子提交变更逐行检查。其余科学六源、研究协议、固定任务人口和六个 initial source 没有因本审查修改。

本审查只读取源码、核 SHA、解析 AST，并写独立审查文件。没有 import 科学模块、Torch、模型、随机抽样、provider 调用、optimizer 或重新执行已由作者完成的文件 fixture。

## 2. 已核对的正确性边界

1. **原身份与任务全集。** CONFIG 除唯一 literal 以外的 envelope 字节必须对应 `e0ce78fd…`；cold helper 对应 `b0d863bf…`。固定研究 source/protocol/plan、26 个 logical task、mode/ancestor/arm/step、独立原 key、私有同账户原 `/1` 来源均核对。旧 transport 的官方 PLAN/ACK/COLLECT 检查并不使用旧科学门；新门绑定当前诊断协议。

2. **完整导出计量。** 旧 `copy_outputs` 确实把全部实际 provider artifacts 与完整 logs 一并计入 128 MiB / 32 文件上限，保留并核验额外 provider 输出。两个 router cache sidecars 单独验证其完整字节和来源，不冒充 provider 输出。新 retainer 在调用旧精确集合门前先用失败即停止的 `os.walk` / `lstat` 完整 inventory 检查；拒绝目录读取错误、链接、special file。

3. **完整 raw 与归档。** 26 分片连续覆盖、逐片 SHA、总 archive SHA、成员安全、原完整 raw index、每字节/大小和精确文件集合共同验证。失败前缀不删减。原 archive / raw / provider copies / metadata 都计入独立本地留存 2 GiB 门。完整原 tar 内容在重建时逐成员解出并与 index 校验，后续 admission 复核 archive SHA 与完整当前 raw bytes。

4. **实际输入与控制回执。** 成功 cold 输入具有完整 mount inventory、固定原 working artifact 集合、原 archive / TASK / checkpoint 身份、完整 parent reconstruction 计量。小的 ADMITTED/COHORT 控制回执由原 CONFIG 的完整 bytes+SHA 传递；checkpoint/TASK/STEP 来自原 mounted archive。两个渠道在新 scientific receipt 中分别与实际消费字节比对。

5. **未知成本不写零。** 输入 mount 不完整时，实际 mounted/storage totals 保持 `None`，只保留 known lower bound，资源资格为 false。science 失败也不从缺少成功 receipt 推断 optimizer 更新为零。retention 成功只表示完整原字节保全，不等于原任务或 cohort 科学资格通过。

6. **资源结算。** producer 的 raw、archive、working export、完整 mount 和 parent reconstruction 被重新加总，额外计入最终 result 与 provider working manifest。stdout 计入导出，但不臆测它在 working 中另有物理副本。原采集端与本地留存端分别计量；不是磁盘写入中的硬 quota 或全云账单证明。

7. **独立原 execute ledger。** 原 H request/launch/terminal、唯一 execute 身份、唯一 submit intent/response、最终相同 provider request/kernel/version 必须一致。历史 UNKNOWN、失败、重复提交或不完整日志不能被普通 success 文件替代。证书只覆盖声明的原 key 与其保留的原提交历史，不声称排除所有未记录外部操作。

8. **cohort 的复用。** 一次从固定 sealed study 载入的 `science_context` 可以供完整 cohort 重用：每条此前成功 retention receipt 的 SHA、其绑定源码、全部 raw bytes/精确集合、资源和原提交历史重新验证；每条 sealed `verify_task` 再执行。该优化依赖上述原成功证据，并非将一个任务的科学结果当另一个任务结果。18 个 updates 与 8 个 readouts 各自完整收集；readouts 还须原 complete18 gate。

## 3. 原子发布修复

旧版本先在 audit output 写名为 ADMITTED 的文件，再复制到 retained root；中间失败可能留下易被误用的 success 名称。最终版改为：

- audit output 写 `ADMISSION_CANDIDATE.json`；它不是可消费的成功回执。
- 先核整个 retained tree 加上两份回执副本的预算，再写 retained root 的 `ADMITTED_TASK.pending.json`。
- 完整 copy、文件和目录 fsync、SHA 和长度检查都完成后，才 rename 为 retained root 的 `ADMITTED_TASK.json`。
- rename 之后 fsync 或后续异常会尝试回撤到 pending；失败前缀和 rollback error 留存，不覆盖旧 pending。

只有 retained root 的最终文件、匹配 SHA，以及原 admission job 的成功终态共同构成可消费事件。文件存在本身不证明进程已经成功提交；发生进程硬终止时也不能据此抢先推进。builder 正式消费的是 retained root 的最终名称，不消费 audit candidate 或 pending；执行 controller 必须继续遵守成功终态条件。

## 4. 限制与下一步

没有为静态审查扩大测试人口。作者正在独立做针对本次原子修复的纯文件故障注入，其执行结果不计为本审查的独立实跑。首次实际任务仍需按固定原 key 获得官方 ACK、真实 cold mount、完整原科学输出、原保全和 admission 终态。任一 UNKNOWN 继续保留未知身份，不能据本审查重派。
