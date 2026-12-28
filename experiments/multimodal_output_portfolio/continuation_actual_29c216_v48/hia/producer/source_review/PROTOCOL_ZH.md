# 原八组 NDU law 的实际 HIA 边界重放 V1R2

本包将**实际成功的 58b6 同点**中的八组六词输入和八组混合 seed 接到已实际通过 R3/C3 的同一个 F64 后端。作者只写源码及元数据、做 AST/compile；没有运行 control fixture、extractor、Core、VM、HIA、Rust、模型或新 reader。本包不是已经通过的数值结果。

## 固定执行边界

实际主机仍是 `x230`，解释器为 `/home/qian/hepta-hia-release-e8e4620c-270d-r3/venv/bin/python3`。复用实际 R2 物化的 `ndu-hia-f64-two-atom-29c21622-v1r2/isolated_source_v1r2`；worker/backend/catalog 三个实际 hash 固定在 `replay_contract.py`。不再安装或修改这 133 MB 后端，不取 Desktop Torch 环境冒充 HIA 环境。

新 producer 根目录是 `/home/qian/HeptaRuntimeTasks/ndu-hia-boundary-replay-29c21622-v1r2`，新 key 为 `ndu-hia-boundary-replay-29c21622-v1r2-first`。正式 normal 仍是 1000 s、2 GiB、100% CPU；内部 work 900 s、closing 最多 60 s、CPU 840/870 s、AS 1 GiB、一个当前可用 CPU affinity。单次官方 native 调用沿原 context 的 60 s / 512 MiB 门，不改原 context、catalog、检查器或 profile。16×60 s 是各调用上限之和，不保证都可用满；外层绝对 900 s work 到期先停止新调用。所有实际资源和失败前缀必须保留。

## 原件准备和启动顺序

1. 根审核并执行 delivery 中 create-only `NORMAL_INSTALL_REQUEST.json`，只安装本包小源码。源安装 120 s 硬截止、CPU 40/50 s、AS 256 MiB、外层 150 s/512 MiB；只 AST/compile，不调用候选。
2. 先完成已冻结 82bccdbe 联合 outer 的实际正常终态。它原字继承 7337888c 的 callback 解码，但真实 ENTRY/normal/source/receipt 是联合包，且本来还执行一次 Q192；不能标成 standalone733 或声称该历史作业零数学。将真实 BINDING、RECEIPT、RESULT、CALLBACK_SELECTION、CALLBACKS_TRANSFER、71_GRAPH_READBACK、SELECTED_READBACK、FILE_MANIFEST、PROCESS、SOURCE_BEFORE、SOURCE_AFTER、ROOT_REVIEW 共十二份文件及四份完整 normal 原件原字传到 x230 独立输入目录。每个目标文件用当前实际 path/bytes/SHA 建 descriptor；绝不重编码 normal 或把 expected 写成 actual。源/transport 有区别：这批是小结果原件，原大科学档及完整 selected raw/CAS 仍由 Desktop extractor 保留。
3. 根填写 `ROOT_INPUT.UNFILLED.template.json` 的实际联合82 extractor 部分并明确两项当前 root 授权；缺任何实际字段即拒绝。`controls/BUILD_REQUEST.py` 仅序列化这些实际来源和包内原 C3 binding 所载 R3 origin，输出 create-only metadata、`BINDING.json` 与精确 `NORMAL_REQUEST.json`。它不生成 PASS、job、lease、tape 或新的实际 receipt。
4. 根唯一执行新 normal 一次。先验收完整联合82 normal/来源，再逐字验证旧 R3 整个 2,377,720 B ZIP、1,875 成员及原成功 receipt/独立 reader identity。旧 R3/C3 科学资格都不重跑。
5. 最后读取新 normal、receipt、完整 `ACTUAL.original.zip`，然后运行本包 `source/read_once.py` 的 saved-only 入口。未来 actual receipt SHA 必须由真实返回填入，不从源码预填。

## 真实 retained state 的所有权

使用旧 R3 的真实 `actual_once_v1r3/private_hia_state`，通过正式 `HIAAgentService.acquire_slot / invoke_lease / release_slot` 延续它已经保留的两个非生产 slot。**不复制 SQLite/lease 表构造另一个 owner，不改 generation，不将旧释放的 lease 再提交，不调用私有 invoke、不用 ctypes 替代。** 本包没有假称新建全隔离 service state。

这种公开 acquire/invoke/release 会真实写入该 retained service 的新 lease 行、归还状态和新 invocation-buffer artifacts，service 初始化也执行其本来就有的 profile 元数据初始化。binding 中 `retained_state_scope` 与 `root_authorizes_public_retained_state_updates` 明确这个可变范围。旧不可变 `ACTUAL.original.zip` 和 `RECEIPT.json` 在前后完整重读同字；新结果、请求、所有返回和失败写入新根。服务状态前后各作一份完整有界原字快照：每份最多 1,024 文件、1,024 目录、32 MiB，无 symlink/非 regular/硬链接，全部路径顺序及 descriptor 二次一致。不会以快照改写实际 owner。

两个新 acquire 返回必须仍对应原 R3 已采用的 generation 1、相同真实 native image、相同 slot，且新 lease id 不得等于旧已释放 id。只要实际状态已变或丢失便停止，不自动重建 context、emit、adopt 或换 source。

新 `PublicLifecycle.acquire` 在实际公共调用返回后，将同一个原 capability 记录到 operation 与 owned，再尝试保全返回、再进入原身份门。返回保全失败时，原异常继续传播；已取得的 capability 已在清理清单中，不能因 `Store.obj` 失败漏记。没有真正返回的 acquire 不捏造 capability。

finally 使用原同一个绝对 closing deadline。`release_all` 对每个实际 owned capability 逆序最多尝试一次公共 release。cleanup 的 REQUEST／RETURN 保全失败只记真实错误，不能挡住尚在截止内的实际 release；实际 release 前仍调用独立的 `budget.check()`。release 抛出后记录 `call_attempted=true,return_observed=false`，不能伪造归还结果或再次重试。所有持久化错误、release 错误、主异常都令整体无法 PASS；原完整记录若不能写出，只保留真实耐久前缀和失败。该保证不跨越硬截止、CPU硬终止、进程被杀或无法分配内存等边界，不能承诺届时仍补齐 cleanup。

## 准确调用账

成功完整矩阵为：

| 工作 | 本次次数 |
|---|---:|
| 公开新 acquire | 2 |
| 新真实 `finite_law_linearize` | 8 |
| 新真实 `finite_law_vjp` | 8 |
| 公开 release | 2 |
| 公开 lease 操作合计 | 20 |
| 本地 `HIALawClient` expected-Core source construction | 2 |
| 官方新 worker tool dispatch / emit / build / evaluate | 各 0 |
| 新 VM、Rust、模型、codec、目标接口 | 各 0 |

这里的 0 emit/build/evaluate 不表示整个过程没有本地检查：两个 acquire 和十六个 invoke 保持官方已有的 Core/ABI/currentness admission，构造 client 也分别生成两个 expected Core 后与真实 retained canonical Core 比较。没有把两个 source builder 求值漏记为零。

client 的完整成功回调为 99 项：2 registration、16 request、16 returned、48完整 buffer、8 primal、8 pullback、1 terminal；边界模块另有 36 项记录，合计 135 个 EVENT 文件。公开 acquire/release 各请求和返回另保留。失败可有已完成前缀及 exception 记录，不能用成功矩阵假称未完成调用已发生。

## 八组的实际数值关系

按两行、每行四模式顺序读取真实旧 native callbacks。每项六词是 `(q,p,x_minus,x_plus,u_minus,u_plus)`；seed 是原真实上游 `(mean_utility_seed,z_seed)`。六词直接 bit-preserving 打包，不重新生成原模型、scalar risk、cubic、费用或目标。

先完成八次新的 forward，保存每项全部 13 个输出和实际 176 B tape；然后八次 reverse 各使用自己的新 tape 和对应原 seed。原 Rust handle 仅作来源字段，不冒充新 HIA handle。全部 104 个前向词加 64 个反向词逐字段严格相等才成功；包括归一化、condition/residual、duration 字段，不能只比 mean/Z 或只比 child gradient。任何一个词不等均保留完整实际返回并失败，没有放宽 tolerance、重算 expected、补零或 fallback。

raw weights 的两个 ambient 导数仍是独立列；不会因旧 wire 的 `q = 1-p` 约束删去一列。原 terminal/current/action/dynamic-root 费用，以及 ρ/κ/risk 和 400-state/feature 链继续由 host 原调用方持有，本包没有重新扣费或冒称整个 C0/400-state 已经 native 化。

## 保全、失败及独立读回

原 C3 `Budget` 和 `Store` 逐字继承，不新增 recorder。普通 acquire 和所有科学 invoke 仍先完整保全请求，正常路径的实际返回先 fsync/读回再进入下一调用。唯一异常是已有 capability 的清理：日志失败仍尝试一次公共 release，全部保存失败与实际返回状态各自记录并禁止成功。正常成功归档仍包含所有公开请求、完整返回、缓冲原字、旧源/normal、实际 before/after、失配和异常；没有删掉任何原件以满足容量门。保全总量和 ZIP 各不超过原 128 MiB、最多 4,096 成员；超限失败，不删原件来满足上限。

`read_saved.py` 不 import HIA、Core builder 或 client：完整核新 ZIP 每成员 CRC/EOF/SHA、source before/after、原 extractor transfer、所有 99 client 回调和公开生命周期。另直接核两条 actual acquire RETURN→owned→registration→numeric lease 连接，并将八份独立 PUBLIC REQUEST／RETURN 完整原字对回同一 lifecycle operation。它从实际 48 buffer bodies 逐字连接 8 新 tape、原六词、原混合 seeds、13/8 字段和 168 条比较；不运行 forward/VJP。普通 RESULT 是原 Store 的 JSON tuple→list 投影，只有这个已声明的比较边界采用 JSON 等价；完整 typed EVENT 和所有 F64 原词另行严格核对。新 reader 外部 normal 仍由 root 审计，内部报告明确没有代读它。

reader 的 work/closing 为 300+60 s，CPU 240/270 s、AS 1 GiB、normal 420 s/2 GiB；源和输入/输出完整读回都计入有限时间。到期直接 `_exit(124)`，不取消 alarm 后留解释器 finalizer 宽限。失败原件、旧 UNKNOWN/unsupported/失败记录全部保留。

## 能证明和不能证明的边界

实际成功只支持这八组已保存真实输入/混合 seed 与原 Rust 返回的逐字边界一致，以及这些新 tape 的实际 VJP 接线。它不证明全部有限输入等价、独立 all-input lowering refinement、整模型 native 化、性能提升或额外自然质量收益。R3/C3 的已知独立 lowering refinement 仍是 unsupported；同程序编译/编码资格和有限实际数值检查不被改名成更强证明。

## V1R1 身份差分

旧 b88 V1 完整保留、未作为联合82正常记录使用。V1R1 只改新namespace、实际联合输出准入和元数据字段，不改8F8VJP/168词、Core、后端、原回调解码、retention或任何资源门。十二份输出和四normal共十六份真实原件缺一即拒绝；其路径/全SHA由根实际取回后输入。联合FILE_MANIFEST及来源报告按真实producer字段连接，x230不重跑Q192，也不声称重新读取其整个608MiB上限档；该大档实际成员原件的运输/根完整读回属于明确root来源边界，报告保留此限定。

## V1R2 最小修订和控制资格

原 `07ab2043…` V1R1 与完整独立 HOLD peer 原字保留。HR-B01 是返回保全早于所有权登记；HR-B02 是 cleanup 被同一已失败的 Store 请求写阻止。V1R2 只新增专用公共生命周期控制、接入 execute、补 saved-reader 两条原件连接，并更新独立 namespace/key。`HIALawClient`、八组 replay/origin、两atom Core、联合82来源准入、原 Budget/Store、run_once/read_once、BUILD_REQUEST 都逐字继承；不改数据、fees、数学、native ABI 或科学资源。

`controls/qualify_lifecycle_control.py` 包含四个固定 fake owned-service 检查：正常两 acquire／两 release；acquire 实际返回后 RETURN 与 ERROR 保全失败；两项 cleanup REQUEST／RETURN 持续保存失败；release 已尝试但返回未知时拒绝第二次 cleanup。它仅调用新控制类和显式 fake service，无任何 HIA/native/Core/model 导入；不能替代真实 native 资格。作者尚未执行四例。根可单独使用 `NORMAL_CONTROL_CHECK_REQUEST.json`：内部20 s硬截止、CPU10/12、AS128 MiB，normal30 s/256 MiB。该独立控制资格不扩大 producer 的900+60资源，也不改成功的20次真实公共操作。

正常生产生命周期现在保存每项 `index/request/return/error/call_attempted/return_observed/retention_errors`，以及两个 `owned` 记录的实际 lease、acquisition_index 和 release_operation_index。成功需要四个 actual control call 和 return 都已观察、全部错误列表为空、两个能力分别对应正序 acquire 和反序单次 release。不能凭请求、预期结果或日志缺失补成成功。
