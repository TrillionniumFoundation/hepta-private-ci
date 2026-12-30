# 571b 两处结果 wire 有限资格载体：独立源码同行审阅

## 1. 结论与固定身份

**结论：`ADMIT_CONDITIONAL_SOURCE_ONLY`。在下列完整已读范围内，未发现要求修改 c0179526 冻结源码的确定必修项。** 本结论允许根继续按正式协议审阅、填写四项源码审阅旗标和考虑首次有限运行；不代填实际分配、进程成功、收集、释放或独立保存验收。实际资格仍为 `null`。

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| 本次 SOURCE_MANIFEST.json | 6,562 | `c01795263d5fc949c8501b5d747c8b2dc2edde4bfbf1dac2a40eb59288e680db` |
| 本次 SOURCE_ORIGINALS.zip | 155,452 | `81f429827bdb52658ce542710fcb4fd5045f8cb9a3be028bb76ff1c5005866dd` |
| 完整父 571b SOURCE_MANIFEST 原件 | 204,221 | `571b4bf5692c9f7e5607cdd211da75b6a5190d455a1fdedc5e6cda86d3401be5` |
| 实际使用的 CORE_BUNDLE.zip 源件 | 90,058 | `92ad2294616165cdca6658543aa75d44885fbbbbb9ee55aa6459bee5d36bae39` |
| 具名 COLAB_ENTRY.py | 20,068 | `be7b3e0f36b4980cc980bde6b5b976bb63273a3c927a0ddfbe04476386eb8316` |

审阅对象原目录是 `repo_audit/ndu_fresh_result_wire_qualification_v1/source_package`，交付位于该任务的 `_delivery`。本报告及完整读本单独保存在 `runtime_hia/fresh_result_wire_qualification_peer_v1`，未修改作者文件。`READSET.json` 包含 55 件原件的完整源路径、保存路径、字节数与 SHA；`readset/source` 保留全部 37 个源码成员，`readset/delivery` 保留全部交付原件。

本任务的意义限于两个具名结果 wire：producer 的 Fraction 记录如何进入独立 RESULT 字段，saved reader 的两个 row bridge 记录如何进入 JSON。它既不是 571b 大实验的代跑，也不能凭有限合成 owner、path_sequence 或 endpoint fixture 证明真实物理、Retained ACK、梯度、硬 codec、NDU 改善或训练成功。89d4 的 FG-B01/FG-B02 历史 HOLD 不变。

## 2. 实际全文审阅范围

以下九个新活跃模块及安装器均全文静读，共 **79,452 B**。函数名和行号都针对上述冻结身份，不是按摘要推测。

| 文件 | 主要完整审阅范围 |
|---|---|
| COLAB_ENTRY.py | bootstrap 162–207；三个顺序 child 的执行与进程组回收 210–242；封档 245–264；完整成功、失败、收尾状态 267–361 |
| controls/MAKE_PRIVATE.py | 17–51 的全源门、原始 root review stdin、两输入 manifest 与 metadata 输出 |
| source/wq_contract.py | 全部固定身份、调用/输出帽、三个时限、四 flags |
| source/wq_io.py | 全部严格解析、稳定全读、create-only Writer、nonrefundable Transcript、完整源 snapshot |
| source/wq_reference.py | strict/capsule 15–36；独立记录及六个 Fraction wire 39–82；完整 endpoint/bridge fixture 85–96 |
| source/wq_cases.py | 全部 35 typed、32 wire、3 bridge 固定修改，不调用生成器取其返回来审阅 |
| source/wq_suite.py | 实际导入来源 21–43；调用前后完整 transcript 46–75；两 phase 全部正负例 78–158；资源与 source-before/after 161–177 |
| source/wq_verify.py | 独立登记计划 18–47；完整保存关系 50–130；第三进程入口 133–145 |
| source/wq_collect.py | 21–152 的全部输入、ZIP 物理结构、平台/源/私有输入、phase/log、再次保存核与失败路径 |
| _delivery/INSTALL_SOURCE.py | 全文；完整 ZIP 预核、AST、逐件 O_EXCL/0400/readback、90 秒工作与独立关闭路径 |

同时全文静读 **11 件原 Python 依赖，41,530 B**：producer 的 `fg_result_wire/ds_exposure/fg_contract`，saved 的 `fgr_result_wire/dsr_exposure/fgr_contract`，支持层 `reader_io/bounded_archive/inert_json/n4_fraction/saved_words`。逐件与完整父 manifest 和目前本地 571b 原字相等。该包没有用 stub 或 monkeypatch 替代真实原依赖。

README、INPUT_AND_EXECUTION、RESOURCE_CONTRACT、固定正例、原依赖 pin 表、root 模板、六份正式 normal 全读。官方 `resource_profiles.original.py` 的本协议定义和 route/contract 检查按相关段阅读；没有声称本次重新审阅了整个 hepta-compute 平台或当前账号状态。作者 BUILD_METADATA 工具作为交付原件保全、核字节，不将其作者自检计作本同行语义证据。

此外安排了一次独立窄读，完整复查 `wq_suite/reference/cases/verify/collect`，再次核 74/109 计数、拒绝类型、保存关系和 root-pinned collector 范围；没有新 must-fix。其结论和限定另存在 `INDEPENDENT_NARROW_REVIEW.md`。本报告的完整范围由本审阅负责，不以该窄读替代其余源码。

## 3. 两个原 wire 与独立 reference 的一致性

### 3.1 输入域、规范 Fraction 与原始输入摘要

原 input 保留完整八字段。分母为真正的 int，范围 `16..2^20` 且是二次幂；四个分子是 list 中的真正 int，满足 `d <= 16*n <= 16*d` 且总和为 d。布尔值不作为整数通过。TAIV 顺序、两 row 共享、target release 前选定和零 parameter update 均有固定谓词。

producer 原 `ds_exposure.record` 生成十字段 typed record；四个 portfolio 分量和两个固定 μ 分量是精确 Fraction，μ 为 `(1/2,1/2)`。`fg_result_wire.encode_record` 在 16–47 行重新接回完整参数和 input 摘要，要求元组形状、Fraction 的精确类型、ROOT/U/TA/IV 标签与零反向/空梯度声明，然后只投影这六个 Fraction 位置。它没有通用 `default=str` 或未知字段转换。

独立 `wq_reference.record/expected_wire/decode_wire` 不导入原 producer 或 saved 模块，按同一固定输入另构造期望。它保持输入分子/分母原字与完整 source SHA；只在 wire 的六个 pair 位置要求约分值。12 个正例包含未约分 input，因此没有把“输入原字保留”误写成“输入必须已约分”。

saved 原 `fgr_result_wire.pair` 要求两键 pair、真正整数、正值、分母二次幂、互素且上下界不超过 `2^20`。原可行输入化成 Fraction 后仍满足此界：约分分母整除原 d；各 portfolio 因其他三份至少 1/16，最大为 13/16；μ 的规范 pair 为 1/2。因此没有因正例里的未约分 input 导致合法原记录被新 pair 门必然拒绝。

### 3.2 类型、JSON 与外壳不变

新 diagnostic capsule 显式区分 bool/int、tuple/list、Fraction、float 位模式；负例中的 NaN 保存为 f64bits，不将 NaN 写入数学 JSON。`wq_io.parse` 拒绝重复键、显式 NaN/Infinity 和指数溢出的非有限 float。它不是原科学 serializer 的替代品。

正例的完整 endpoint 含 `2^53+1`、`2^64-1` 以及 opaque word 字符串。实际 JSON 从 Python 原字写入，读回后由 strict 比较与完整规范字节检查核对；没有经 JS 重序列化。原 endpoint 的 wire 只换一个 root_exposure 字段；saved 的 row_bridge 只换 record，其他字段在 fixture 中逐项保持。

`reader_io.same` 在父科学保存接口有意识别 list/tuple 的 JSON 投影；本资格的请求/返回 capsule 使用更严格的 `wq_reference.strict`，同时保存原类型。因此没有沿用旧 tuple/list 等价去掩盖需要本实验检测的 wire 类型差别。

## 4. 12 正例与 183 次直接登记调用

12 行固定输入覆盖分母 16、32、64、256、65536、1048576，四种极端 1/16 份额、均分、不对称和未约分 input。此次只通过保存整数检查验证该表的合法性；没有调用任何项目 fixture、wire、reference 或 checker。

| 直接 API | producer phase | saved phase |
|---|---:|---:|
| 原 record | 12 | 0 |
| 原 encode_record | 47 = 12 正 + 35 负 | 0 |
| 原 endpoint | 14 = 12 正 + 2 负 | 14 = 12 正 + 2 负 |
| 原 row_bridge | 0 | 15 = 12 正 + 3 负 |
| 原 typed_record | 0 | 44 = 12 正 + 32 负 |
| 原 record_wire | 0 | 35 负 |
| 标准 JSON 对未投影 Fraction 的旧错误负控制 | 1 | 1 |
| 合计 | **74** | **109** |

合计 183 是注册 wrapper 的直接调用，181 次进入原 wire/参数 API；不等于包括内部 helper 的全部 Python 函数调用数。两次标准 JSON TypeError 只演示新 fixture 中旧未投影类型仍被拒绝，不是重跑 89d4。

`wq_cases` 的 35/32/3 数目从静态 AST 直接 add、literal loop 和固定 return 列表独立核出。每一类具体修改都读到原 API 的相应拒绝门；没有发现必然成为合法空修改的注册负例。完整负例集合是有限集合，不声称覆盖所有不合法输入。

每次调用先写完整 request 并 fsync，再执行；随后写 reply、错误种类/信息及 argument-after。只有 ValueError/TypeError 能成为预期拒绝；资源、时限和其他 BaseException 不被吞为负控制通过。unexpected accept/reject 会留下 failed_case，最终不允许 passed。保存请求和返回数分别为 148、218，小于各 phase 256 事件帽；每行 16KiB、每 transcript 768KiB，发生帽失败只能保留真实 prefix。

## 5. 独立保存核的覆盖和边界

第三个独立 child 运行 `wq_verify`，既不导入原 producer wire，也不导入原 saved wire。它重新构造固定调用计划，逐条核完整 request/reply 顺序、typed capsule、精确返回、negative rejection、argument-after、API 计数，12+12 份实际 JSON 的规范完整字节和 pin，以及 phase namespace 的全集。它不是只看 phase `passed` 字段。

此独立性指 **不重放被测 wire**，不是所有测试元件都出自互不相干的实现。suite 与 verifier 共享冻结的 `wq_reference` 和 `wq_cases`；本同行因此全文核这两份共享预期，不能仅用 verifier 成功当作一般正确性证明。它验证固定六 Fraction 的往返及外壳保存，不构造科学图，不证明真实反向值。

`wq_collect` 再次独立消费收回的保存证据。其核心链为：

1. 根传入的完整 EXECUTION_STATE SHA → 13 件收集原件 → state.outputs 的精确十文件全集和各 full pin。
2. 整个 WIRE_EVIDENCE ZIP 的字节/SHA、常规 EOCD、local header/central extent、完整无重复 namespace、逐成员 CRC/EOF/原字。
3. archive 中的 entry、两 private 输入、原 platform before 文件、抽取 core 全部成员 → 本地冻结 source 和完整 manifest。
4. before/final attestation 的唯一下游完成字段、完整 process 资源；source-before/after 完整文件集合相等。
5. 两 phase transcript/24 JSON 全部再次保存核，并等于第三进程已保存 verifier RESULT；三个 child 都是 RETURNED、exit0、非 timeout；六份 stdout/stderr 原件完整存在并接回各自 pin。

collector 不核官方 PLAN/EXECUTE/COLLECT 的完整授权状态或实际 owned release；源码 143–144 行和文稿明确为 root 的责任。因此它的 PASS 必须与本 task 正常请求、实际 router lifecycle 和 root 对 terminal state 原字准入合并，不能孤立采用一个任意 state SHA。

两个非阻断的 schema 精度边界如实保留：collector 的 child.streams 循环没有额外要求该 map 恰好为对应两个名字；部分资源/元数据字典用 Python 普通等式。实际冻结 carrier 构造完整两日志 map，顶层又独立要求全部六日志及其 pin，且 state 是 root 绑定的真实原字；没有据此构造出本合同下不完整实际被接受的反例。不能把该结论外推为面对任意伪造元数据的通用 JSON 类型安全定理。

## 6. 三进程、来源隔离和完整关闭

carrier 只有三个注册顺序 child：producer → reader → saved_verify，每次最多一个存活。producer 使用自己的三个原模块；reader 使用另外三个原模块和五支持模块；每 phase 在首次导入前排除已加载同名模块，导入后将实际 __file__、完整字节 pin 接回 `ORIGINAL_PINS`。不混入另一端 wire。

支持层虽然含旧科学 Archive/Writer/Deadline，资格路径只需要 `require/same` 等类型支持；不会构造这些旧资源对象。`dsr_exposure.row_input/following` 原字保留但不调用；因此没有把合成 path_sequence 误作实际 retained causality。

外层开始即设置 task_start+240 硬闹钟；三个 child 的 deadline 分别取 task_start+180 与当前时间+60 的较早者。每 child 独立 session/process group；timeout 或异常在 finally 中回收该组、保存真实 stream 文件并 fsync。hard_close 先尝试 kill 当前唯一 owned child，最后无条件 `_exit(124)`，不会因子进程错误重新获得工作时间。

退出进入 close 时截止是 `min(task_start+240, now+60)`，没有刷新总钟。源 before/after 和 private 输入重读失败加入 closing_errors，不能维持成功；archive failure 或 state 发布失败也不会给退出0。未开始的 phase 保留相应状态，补空日志只是完整 output namespace，不声称该 child 已执行。

正常关闭逐原件 fsync→父目录 fsync→完整 EOF/pin，并将完整 evidence 收为 ZIP_STORED。硬截止、CPU硬杀、掉电等只能保证已完成 fsync 的 prefix；不保证在硬退出之后生成完整 RESULT/ZIP。metadata/collector 在其输出 Writer 尚未创建前的错误主要由正式宿主 stderr/lifecycle 保全，不能称为总有本地 FAILED_PREFIX 文件。以上边界不把失败转成通过，也不要求降低任一原 gate。

## 7. 资源上界逐项复核

| 层 | 工作/关闭/绝对墙时 | CPU soft/hard | AS | 说明 |
|---|---|---|---|---|
| 官方 private CPU600 | 原 profile 600 秒 | 550/560 | 16GiB | 入口实际资源记录严格匹配；FSIZE4MiB、NOFILE64、单核、nice15 |
| 本包 carrier | 180/60/240 秒 | 120/150 | 512MiB | 入口主动降低；源码观察、3 child 管理、封档 |
| 各 child，共3个 | 各≤60秒且共享180秒工作窗 | 30/45 | 256MiB | 顺序执行；不得视为每个重新获得完整任务钟 |
| metadata | 60/15/75 秒 | 30/45 | 256MiB | 正式 normal timeout90/memory512MiB |
| independent collected reader | 60/15/75 秒 | 30/45 | 256MiB | 同上；原 wire 重放0 |
| source install | 90/30/120 秒 | 30/45 | 256MiB | 正式 normal timeout180/memory512MiB |

父加三个 child 的 CPU hard 和为 `150+3*45=285` 秒。AS 是每进程限制；没有宣称它们是同一个 aggregate memory quota。两个限值并不构成性能成功保证，尚需实际环境/内存/时间资格。

原始 evidence 各独立组件上界和为 **2,884,544 B**：精确 bundle 90,058、精确 entry 20,068、全 core 87,442、两个 phase 各1MiB、独立 saved result64KiB、root review128KiB、平台两文件合256KiB、两份 source report合64KiB、wire result64KiB。小于 raw evidence 总帽 **3,670,016 B**。两个 phase 的 nonrefundable Writer 和 Transcript 都在写入前登记，不因 partial write 退回配额。

最多256个 regular member、UTF8名字最多192B，固定 ZIP_STORED、无 ZIP64/descriptor、seekable输出，无注释。local header 为30B、central header为46B，名字在两处各一次，EOCD22B，故

\[
 B_{zip}\le3,670,016+256(30+46+2\times192)+22
 =3,787,798<4,194,304.
\]

这不是压缩率假设。封档前完整 inventory 以及封档后的每成员 SHA/CRC/EOF 都在入口中；异常 ZipFile.close 仍使用同一实际 FSIZE4MiB 文件，达到上限导致 FAIL。不能因缺少通用 CappedFile wrapper 就声称该代码没有硬文件帽。

六 stdout/stderr 独立导出，各实际 FSIZE4MiB，不挤入 evidence ZIP。最大总导出

\[
6(4\,\mathrm{MiB})+4\,\mathrm{MiB}+6(128\,\mathrm{KiB})
=30,146,560<32\,\mathrm{MiB}<96\,\mathrm{MiB}.
\]

中间 six control/platform 位置为四件非ZIP自有控制与两件平台原件。实际导出11自有+2平台=13；采集上限32MiB来自正式 normal，原平台96MiB未改。单个 stream 达帽即只保存完整已写 prefix，不能宣称未被截断的成功运行。

## 8. 源安装、私有输入与六份正式 normal

完整 installer stdin 为207,599B，整个正式请求214,699B，低于1MiB。独立核解码后的 packet 正是155,452B源码ZIP，37成员、全部CRC/EOF和manifest一致。安装器在首次发布前核所有成员和AST；新 root必须不存在，不恢复未知旧输出，逐文件O_EXCL、chmod0400、fsync和稳定readback；关闭只保原成功前缀和错误，不自动换key。

MAKE_PRIVATE 完整核安装 source/MF，严格只接受固定 root 模板中 passed、四 flags、当前 source-MF字段的规定变更；保留原 stdin。两输入是 CORE_BUNDLE 与 ROOT_REVIEW，不需要旧大科学档、target、模型权重或live tape。两者最多221,130B，低于本包640KiB及原官方8MiB/16输入帽。

六份正式请求的脚本、参数、stdin、源MF、host/CPU/nice/memory/timeout均已逐字段核。source install 是 `/usr/bin/python3 -I -B -u -c <完整installer>`；metadata和saved使用绝对冻结路径。PLAN固定新task、Colab、qiqian、CPU、timeout600及既有private profile；EXECUTE/COLLECT只绑定同一个新request-id。没有借用旧340、codec或unknown任务的runtime。

当前来源能力复用的是保存的官方协议源码；本同行没有读取实时账号。ROG SSH健康不说明某个 Colab账号可分配。已有其他任务 assess/retirement 的 UNKNOWN 必须保持原身份与真实历史，不能用本包新正常请求重演旧操作。本报告不授权任何 allocation、retire、execute 或远端安装。

## 9. 实际准入仍需补齐的内容

1. 根对本次精确源码、四项 source flags、官方当前路由和固定账号作正式审阅；模板当前四项false，actualnull。
2. 真实 source install/metadata正常请求、start/status/logs，全部 installed source与private两输入原字；安装成功不是资格运行成功。
3. 本task真实 PLAN/EXECUTE/COLLECT原件、owned runtime身份和最终release；不能仅使用ready样本或历史成功。UNKNOWN按原官方身份调和，未经明确授权不重发新key。
4. 三child、183直接调用、完整13产物与全ZIP，本包实际源码前后、资源与失败状态。第三保存进程和外部collector各自的真实退出及输出必须分别保留。
5. 根只在全字读回 EXECUTION_STATE 后填写 saved normal 的真实目录与SHA；collector不能为自己制造这份根信任来源。

若未来全部有限case通过，其结论仍只是本包给定输入域中12个registered正例和固定负控制的两个具名wire资格。真实571b endpoint/ACK/loaded RESULT的完整科学关系、VJP数值误差、训练和目标收益仍没有由本包证明。

## 10. 独立可复核包与检查计数

`VERIFY_STATIC_METADATA.py` 只读本审阅保存原件，使用标准库JSON/ZIP/hash/AST及字面整数关系，不import项目、不调用其case/reference/verify。实际执行该元数据脚本得到 **454项关系通过**：37源码成员、20 core成员、17 delivery ZIP成员、11原模块父pin、55完整读本当前原字、22源码AST+1installer AST、6normal及固定计数/字节上界。完整报告见 `STATIC_METADATA_VERIFICATION.json`，原本地工具返回见 `METADATA_EXEC.original.json`。

454 不是语义正确性的统计证据，也不替代本报告的逐段论证。项目函数、原wire、候选、模型、保存checker、H、云和Git调用均为 **0**。报告及完整读本封存后，原c017、父571b、历史89d4与全部实际记录仍保持原样。
