# HIA boundary replay V1R2：公共能力清理修订

本片是作者的完整差分说明，不是独立同行批准或实际资格结果。原 V1R1 MF `07ab204375dd47258151265de03c178224ec40729ae4bffde1003aa20882a377` 保持冻结、HOLD；其完整独立 peer 的 HANDOFF/REVIEW 原字收入 provenance。没有对旧包补写成功，也没有运行本包 producer、saved reader 或 fake control cases。

## 两个明确缺陷及对应控制流

HR-B01 的旧路径是 actual acquire 返回 → Store RETURN 写入 → 外层 owned 登记。RETURN 写失败时，真实能力没有进入 finally 的清理列表。新 `PublicLifecycle.acquire` 则在实际调用返回后先保存 operation 的真实 return、`return_observed` 和 owned 中同一个原对象，然后才做 RETURN 保全。已有 lease 身份检查仍由 execute 原位置执行，没有放宽 generation、image、slot 或新 id 的要求。请求保全失败仍禁止普通 acquire 执行；service 没有返回时不推造 lease。

HR-B02 的旧 cleanup 使用同一个 operation 包装，PUBLIC REQUEST 保存失败会在公共 release 调用前抛出。新 release 清理专门使用同一 Budget 的绝对关闭期限：尽力保全请求；若保存失败则记录真实 retention error；独立 `budget.check()`；实际 `service.release_slot` 最多调用一次；记录真实返回或原异常；尽力保全完整 RETURN／ERROR。它不以 Store.check、文件容量门或写入成功作为实际 release 的先决条件。

`release_operation_index` 在该次 cleanup 调度时固定。每次实际调用前标记 `call_attempted`，只有真实返回后才标记 `return_observed`。如果公共调用抛出，return 留空，不能据此称已归还。第二次 `release_all` 直接拒绝，不重放未知 release。下一已登记能力仍按逆序进入同一清理期限，不换 key、不追加宽限。

正常路径所有保全仍成功，操作仍为 acquire F、acquire VJP、16 次既有 invoke、release VJP、release F。客户端 close／abort 只结束客户端，不伪装公共 release。旧 Budget、Store、run_once/read_once 全部逐字继承，关闭期到期仍直接 `_exit(124)`，无 signal cancel/finalizer 宽限。

## 成功门与异常保留

每次 `_save` 失败会同时进入该 operation 的 `retention_errors` 和全局 control errors；ordinary acquire 会继续抛原异常。finally 的 release 只将这些保存错误与公共调用错误分开记录，并不把任何一种错误降级成可成功的警告。

execute 最终需要：无主异常；无 closing errors；`public.complete((FORWARD, REVERSE))`；原 16 invoke、8 context、168 词比较全通过。complete 又要求四个控制调用/返回均实际观察、全部 operation error 和 retention error 为空、两项所有权和反序单次归还索引精确。生命周期文件自身的写失败也被记录，主错误不再被该次后续写异常静默替换。

如持久化持续失败，完整新 archive/receipt 可能无法形成。这时只保留实际已耐久前缀与非零／缺 receipt，不捏造 PUBLIC 文件或 PASS。硬 deadline、CPU硬限、进程杀死、内存耗尽仍可能终止清理；本修复承诺的是捕获到的普通 Store 异常不能在原关闭期内人为挡住公共 release，并不越过这些硬边界。

## Saved reader 的新增直接连接

1. 核四个控制 operation 的完整字段、index、call_attempted、return_observed、error 和 retention_errors。
2. 将八份 `PUBLIC_00..03_REQUEST/RETURN.json` 的完整原字与同一 lifecycle 中记录的规范字节逐一核同。完整 ZIP 的 CRC/EOF/SHA 门先行，不凭 path 或 digest 声明绕过正文。
3. 核实际 acquire RETURN → owned lease → `hia_law_registration.binding.lease` 两条直接连接，继而沿原 reader 已有关系到16次 numeric lease。
4. owned 中的 acquisition/release index 必须为0→3、1→2；原实际 release 回执仍全部检查。

这是给旧 peer P01 增加独立纯数据连接，没有新增数值重算。读回仍不导入 HIA、Core builder、client 或执行模型。它仍明确不代 root 重验外部 producer normal；外部 normal 必须由 root 真实验收。

## 四个受限 control checks

新脚本 `controls/qualify_lifecycle_control.py` 只导入 stdlib 和上述控制类，使用明确命名的 FakeOwnedService/FakeStore/FakeBudget。四个固定 cases 为：正常双角色顺序；acquire RETURN 和 ERROR 保存失败后仍释放；两项 cleanup REQUEST 和 RETURN 持续失败后仍逐项释放；公共 release 返回异常后不重试。正常 fixture 保存四对请求返回，三项异常 fixture 均核不允许 outer success。

作者只做 AST/compile 和源顺序检查，四例均未执行。给 root 的独立 normal 模板使用20 s内部硬截止、CPU10/12、AS128 MiB，外层30 s/256 MiB；它是控制行为资格，不是 native 或科学成功，也不增加 producer 的 work/closing 预算。

## 保持原字的实际科学边界

HIALawClient、boundary_origin、boundary_replay、two_atom_core、extractor_admission、c3_origin、saved_inputs、Budget、Store、run_once、read_once 和 BUILD_REQUEST 均原字继承。仍消费联合82真实 normal 与16份选定原件，旧733只作表示来源；仍复用实际R3 retained state、R2后端与解释器，不重新 emit/build/evaluate/物化。

成功矩阵仍为8 forward＋8 VJP、104 primal＋64 reverse词、8个实际176 B tape、135 EVENT、2 fresh acquire＋2 release，全部20次公共操作。2次本地 expected-Core source construction 如实计数，官方新编译/评估、VM、Rust、模型、目标调用均0。原费用、原混合 seed、任何数学操作顺序都没有改变。

新 producer 使用单独 `ndu-hia-boundary-replay-29c21622-v1r2` root/key/output。输入 actual slots 仍由 root 从真实原件填入；没有预填未来 lease、job、receipt、PASS。之前已安装/保存/通过的资格和旧 HOLD 包不被覆盖。
