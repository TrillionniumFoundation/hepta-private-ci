# Worker warm v7 运行核与 walk-error 修订 01 独立窄审

## 结论与适用范围

首批源码存在确定 F1：`os.walk` 未提供 `onerror`，额外目录的 `scandir` 错误可能被静默跳过，因而仅比较全部已知文件集合不足以证明完整库存。FIX01 对三个相关遍历点增加原异常重抛，修复了这个确定缺口。限定已完整阅读的七个运行核、六份父源精确差分及 FIX01，未发现第二个确定源码阻断。

这是源级结论。未执行 AST、import、候选 Python、Cargo、SMT、H，也未写宿主、tree、commit 或 ref。原 v6 是真实失败，不升级为通过；本轮 40 项尚无审计者实际结果。完整最终 freeze/map/request 尚未进入本次读取范围，必须绑定 FIX01 三份新字节后，才能把本报告用于最终候选。七份未改直接依赖只沿既存审阅，不在本轮重新声明全文语义审计。

本次 23 个不可变 Git 对象共 249246 B，首末全文相同，逐件 SHA256 相同。读取清单及用途见 READ_IDENTITIES.json。六份父源是完整字节读入与差分重构范围，不冒称重新审过整个历史 Owner。

## 1. 真实父状态与新的活动范围

新根固定为 `/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7`。新日志、tmp、transport 和结果归 v7；实际 checkout、Cargo home 与 target 继续使用原 v6 canonical 路径。主入口已不调用 `copy_parent` 或 `dependent_cache`；旧复制函数仍保留，但不是 warm 执行路径。

`warm_state.admit` 消费原 v6 完整 RESULT、OUTPUT_MANIFEST 和确切失败 H 身份。它要求原六项 profile 通过、编译 incomplete、后续阶段 not_run，并明确保存编译 -9、wait/ECHILD、双 EOF 与 `process_group_absent=false`。该历史组状态不被新两次 /proc 观察覆写。SAVED_PARENT_JOIN 是作者保存字段投影；本轮核其与准入代码相接，没有重新下载 4019941 B 原 RESULT，亦没有把该投影视为新的实际进程观察。

源级闭包要求原 100 source pins、12 清单成员、10460 文件/110331776 B checkout、2268 项/343508292 B 输入缓存。晚期 FINALIZATION_FAILED 与旧 AUTH 在本轮首次实际读取时固定 pin，同时核明确语义；源码没有编造它们未保存的历史 SHA。

受保护库存排除 checkout、target 和 Cargo home：checkout 另有完整原表首末逐字校验；target/Cargo home 是明确允许生成变化的两处既有域。其余原 source、transport、validation 和 dependency manifest 的正文、metadata、目录库存首末必须相等。原 2268 输入仍从固定来源完整读两遍，随后当前 Cargo home 的原清单内容也有两遍 pin/metadata 门。这些检查并不宣称不存在任何持有旧 FD 的外部写者。

## 2. F1、反例与最小修复

首批 `protected_snapshot` 和 `inventory` 使用默认 `os.walk(..., followlinks=False)`。作者相邻静查后补充 `byte_inputs.tree_identities` 的同类问题。考虑全部 expected 文件位于可读目录，另有一个普通目录被父目录枚举，但其 scandir 抛 PermissionError：默认遍历可以不进入该目录，全部已知文件仍核同，额外目录中的未知正文因此没有被发现。这个反例是源码边界推导，不是声称实际 v6/v7 已发生权限错误。

FIX01 三处均仅增加局部 `walk_error(exc): raise exc` 并传入 `onerror`，共 3 hunks、12 增/3 删。新的行为为：

- 额外不可读目录、已知成员所在不可读目录及其它目录 I/O 错误均保留原异常并拒绝；不把它们解释为空目录或不存在。
- 正常可读遍历的文件处理、顺序、SHA、metadata、无目录链接及最终集合门不变。
- `admit/after`、`close_check` 和 `finish` 的原错误接管仍有效；结果首错及已发生全局 IO 费用保留，未完成快照不能标为 complete。
- 输出 inventory 的晚期失败仍经 FINALIZATION_FAILED 和非零终态表达，不改已保存原 RESULT。

固定修订身份：

| 文件 | bytes | SHA256 |
|---|---:|---|
| warm_state.py | 12501 | c8199a5fe43a75a1c440a89046b1a74e227df5773e9c1ee0d07eee13f53057ef |
| worker_build.py | 17300 | b68bba917b6cd30954e23fd8798adf5c243a84a65849b7f5de40b23eb4862bf3 |
| byte_inputs.py | 9534 | 211c924223df1d5f3da78bde4f3fd1e1d365eb9e6cf4e1eedf062e5ba65cea9f |

FIX01_INDEX 为 `75ef7c4aad7fbcb1761eefdd495421a306fb4bb0`。原首批对象保持不可变，不能把其历史状态写成已经包含修补。

## 3. 八根计量与原 Owner

磁盘计量明确包含原 assets、失败 v1–v5、活动 v6、新 v7，共八根。20 GiB 聚合上限不变；活动 v6 整根与 v7 整根合计受 12 GiB 上限，包含其中受保护字节而非仅计新增文件。原 assets 2 GiB 门、开始前 12 GiB free 门、最多 600 次完整扫描及完成采样后的 +10 s cadence 保持。

只有 v1–v5 落入 `RETAINED_ROOTS` 的跨样本 metadata 等值门。活动 v6/v7 不被误用该跨样本不变门，因此正常 Cargo 生成不因其属于活动根而必然触发旧 retained-root 错误。strict 扫描仍检查一次扫描内的稳定元数据。保留失败目录变化只增加计数差和前后摘要，`exact_changed_paths=null`；原 digest/count 无法还原确切删改路径，未伪造归因。

所有普通文件按路径大小计费，硬链接重复计费偏保守；许可证只沿既定两种精确关系。计量为有界采样，不是原子内核磁盘配额，也不证明 20 GiB 必足以完成构建。

新的 /proc 两阶段为 before_warm、before_compile，加入 v6 精确 unit/root。相关 cgroup 命中仍拒绝；同 UID 不可读 cwd 保留 unknown/coverage=false，不上升成不存在。旧 `process_group_absent=false` 保留。未新增 kill、后台循环或替代 Owner。

## 4. 原 17 项与音频 23 项

真实 Cargo 仍使用原 lock、default features、固定离线环境与同一 `--test generation_execution --lib --no-run` 产物。原 profile、compile、borrow、runtime、memory、audio 逐组状态保留，十命令及 17+23 名称/语义未变。过去六项 PASS 不计入当前 `passed_cases`。

同一次真实 lib-test 供三 memory 与 23 audio 使用；integration 与同次 rlib 门沿既存检查。新源码没有将独立镜像、旧 8 个 NDU 测试或 Python 文件案例代替 worker-host 资格，也没有把默认 Unsupported、原 grant、真实神经模型/物理 MAC/decoder 未证明范围放宽。

## 5. 准入、预算和失败收尾

bootstrap 在 compile/exec 前固定 freeze 与每个模块原字节；新增 warm_state 置于 worker_build 之前加载。原 bounded reader、source-before/after、完整 checkout、compiler、原缓存、authority 和真实 artifact 终末复核路径保留。原全局 8 GiB/200000 读调用、1 GiB 写输出、8 MiB metadata、256 输出件以及 H1800/work1680/final1760/共享 Cargo1500、4 GiB/CPU200 合同没有提高。

新增 protected 快照每遍最多 512 文件、1024 目录、64 MiB，单件最多 32 MiB；时间与全局 IO 仍登记。固定缓存 343508292 B 是认证 payload 大小，不把它误称一切失败分支的独立返回字节帽；所有真实返回仍由原全局 reader 先预约并计数。

`finish` 保持先构造严格 JSON snapshot，再 create-only 写入；正文原字节与解析后对象均严格回读。tuple/list 不再构成正常收尾误拒。输出 manifest 建立前后各遍历一次并核完整集合；FIX01 将目录错误纳入原晚期非零。最终 strict disk 检查失败时原 RESULT 保留，另存 FINALIZATION_FAILED，不能只凭早期 `passed` 字段报告实际通过。

## 6. 精确差分与剩余验收

六份 v6 父源到首批 v7：24 hunks、71 增/49 删，全部正反重构相等，拼接 diff 与原 WARM_DELTA.patch 的 19150 B 逐字一致。首批到 FIX01：3 hunks、12 增/3 删，正反重构与 1717 B 原 patch 逐字一致。新 warm_state 为独立新增源，未伪装成旧 Owner。

本轮未读最终 map/freeze/request，因此尚须核：三份 FIX01 pin 被唯一消费，其余四新核和原依赖不变；固定新输出/旧活动根身份对应；最终 authority 绑定真实失败前件；全模块闭包、预算和派发参数一致。上述是具体最后接线范围，不要求重复既有模型或增加新资格框架。

审阅材料以不可变 blob 保存；分支发表与任何实际派发仍由 Root 完成。
