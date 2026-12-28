# Joint R1 已安装源：独立两步恢复协议 V1

## 适用范围与历史

本包只消费封存 MF `a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4` 对应的 241 个已安装原件；不把此控制脚本加入原科学 MF，不改 8 个数学模块、193 件继承源、输入、阈值或科学预算。

原安装 job `1a2bb1a8e24-49c7-41f0` 的 exit124、空两流、缺 RESULT 永远保留。原库存 job `1a2bb1ef37d-49c7-424e` 的首次 START 为 launch_unknown，后由真实 normal/status/logs 收口为 succeeded0；不改写首次启动历史。其完整库存 91039 B / `8de217a5d76ab14d6c13eabbe75cd1b3769603794feac4c93be3042dc257009a` 显示 241 件全部同字、缺/异/extra 均0，44 件0444、197 件0600。库存 wall0.74826556s不是本包执行时长。部分0444支持原安装在权限封口途中退出的解释，但不追认缺失的116件AST原输出。

本包一个独立标准库脚本有两个严格模式。作者仅 AST/compile此脚本；没有执行任何模式、权限操作、模型或科学函数。

## 第一步：qualify（纯只读源码资格）

固定输出为 `.../source_qualification_once_v1r1_readonly_v1`，新 key 为 `ndu-joint-raw-gain-source-qualification-29c21622-v1r1-readonly-v1`。

1. 核实际 CPython3.14、解释器 resolved path、外部控制脚本全字SHA。
2. 一次读取原 source ZIP，整档SHA及241成员全部EOF/CRC/SHA核对；MF与原安装器仍是原pin。
3. 读取且保存固定原库存；严格核44/197旧模式与全241个原字。
4. 前后两次完整已安装源快照：closed relative paths、无符号链接/特殊文件/多硬链接、全部文件集合、逐件完整SHA，dev/inode/uid/gid/nlink/mode/mtime/ctime，以及目录集合。每次快照本身还进行前后元数据清单一致性检查；不将该有限检查称为恶意并发下的事务快照。
5. 在实际Python3.14中对116件源逐件 ast.parse 与 compile(...,'exec')，从不exec或import编译产物。保存每次完整请求/返回，共232条。实际warnings完整保存并输出到stderr，不抑制；root还须审其是否影响后续原科学零stderr门。
6. 当前权限原样报告。成功资格仍预期 `permission_seal_0444_complete=false`；该模式没有fchmod调用。所有内容、inode、owner与元数据前后必须完全相同（atime不作稳定属性）。
7. 输出新RESULT、完整小ZIP、成员表、RECEIPT；不伪造旧安装RESULT。

本步成功只表示当前原字与语法资格，绝不表示权限封口、原安装成功、preflight成功或科学执行授权。

## 第二步：seal-permissions（根另行授权，仅权限）

固定输出为 `.../source_permissions_once_v1r1_v1`，新 key 为 `ndu-joint-raw-gain-source-permissions-29c21622-v1r1-v1`。

源请求模板仍有一个未来实际值：`<ACTUAL_QUALIFICATION_RECEIPT_SHA256>`。root必须先核第一步真实normal/完整两流、RESULT/RECEIPT与全档；随后独立决定是否执行第二步。脚本还要求精确授权参数 `root-authorized-exact197-permissions-v1`；第一步拒绝携带该参数。

第二步先重新核同原ZIP/源/库存，再读取第一步真实RECEIPT和完整归档，逐成员SHA/CRC/EOF、全116 AST请求/返回及前后源快照核同。当前所有source bytes、inode、uid/gid、mode、mtime/ctime必须与第一步末快照一致，才进入任何权限操作。

精确197个目标完全由固定原库存SHA导出，按相对路径排序；本包 `metadata/PERMISSION_TARGETS.json` 展示完整名单。先把全部197个请求（原字pin、inode/owner/模式与新0444）保存到PERMISSION_PLAN，成功同步后才进行第一项变更。原44个0444文件不调用fchmod或目标fd fsync。

每一项目标：

- 使用逐级 O_NOFOLLOW 目录fd和只读文件fd打开；核单链接regular、全字SHA与前快照 dev/inode/uid/gid/nlink/mode/mtime/ctime一致。
- 只对该fd执行 `fchmod(fd,0444)`，再 `fsync(fd)`。
- 从同一fd重新全字读取并核SHA，记录实际返回；要求inode、owner、nlink、长度、mtime原值不变，mode成为0444。ctime因权限改变允许变化并原样保存。
- 不重写/复制/替换/删除任何source内容，不对原source目录反复fsync；其目录项未改变。报告输出的新目录与文件仍按自身持久性同步。

成功路径197项，每项一request一return，共394条。所有241件再次全字与完整属性核验；原44件连ctime也必须不变，目录快照必须相同，最终241件均0444。新结论是“原字不变的独立权限封口完成”，仍不改变旧exit124。

不做自动重试或回滚。如果deadline或错误发生在某次fchmod附近，允许只留下真实部分元数据变更：已持久的完整PERMISSION_PLAN给出唯一可能范围；OPERATIONS在关闭预算内保存已观察前缀，不宣称每项已经独立durable ACK。最终PASS必须全197项与全源后快照成立。若硬截止前来不及保存记录，保留现有持久前缀和非零normal；之后由root另作只读库存，不能原键或原输出目录自动续做。

## 资源、关闭与真实normal

| 模式 | work / close / 内层total | CPU soft/hard | AS | normal |
| --- | --- | --- | --- | --- |
| qualify | 60 / 15 / 75 秒 | 40 / 45 秒 | 256MiB | 90秒，1CPU，nice15 |
| seal-permissions | 120 / 15 / 135 秒 | 40 / 45 秒 | 256MiB | 150秒，1CPU，nice15 |

这些都是新source-control上限，不是实测成功保证；不扩大任何科学预算。

work超时永久锁存，抛异常前先武装原绝对hard bound，防止异常展开期间丢失一次性闹钟。进入closing时短暂屏蔽两信号，仅更新为 `min(entry+total,work_end+close,已锁存hard_bound)`，不会重新给完整宽限。剩余时间检查覆盖每个重读、归档、receipt和stdout阶段。closing到期或新的CPU信号直接 `os._exit(124)`，不再经过ZipFile.__exit__或解释器finalizer；正常末尾flush后同样 `os._exit(0/1)`，不取消计时器。

单个metadata文件≤1MiB、run总原字≤4MiB、≤32文件、ZIP≤8MiB；run+ZIP+两外层控制≤16MiB。全部源raw3,263,438B，候选内容不解码为对象。实例上限为硬门，不因超限裁剪返回或扩预算。

根保存新normal REQUEST/START/status/完整stdout/stderr原件，核同key、host、Python/argv/cwd/声明资源、job身份、正常终态及退出。脚本中的EXPECTED_NORMAL_REQUEST明确只是期望请求，不能替代工具的真实normal证据。

完整准入需要：normal成功退出、两流完整、最终RECEIPT.passed=true、RESULT同义通过、所有声明archive成员全SHA/CRC/EOF。若RESULT数学/metadata检查通过而归档或receipt失败，整个操作仍失败；缺receipt绝不以stdout摘要补成PASS。

## 原preflight/admission保留

实际 `gain_io.source_inventory` 读MF与所有源字，未消费旧installer RESULT；本独立资格能作为root审阅证据，但不能自动设置原root-review授权字段。

原 `gain_admission.admit` 仍要求相同科学MF、publication、root source review、实际current-host preflight以及单次科学授权；preflight仍检查23个声明输入、原环境与容量。此脚本不打开这些输入的实际路径，不导入gain_io/admission/模型，不运行preflight。两步结果均固定 `preflight_still_required=true`、`scientific_start_authorized=false`。

## H2 planner交叉范围

已与ndu_theory对齐其独立R1设计：bounded scandir逐entry checkpoint；同层所有名称统一排序以保持旧Path.parts序；nofollow/stat/alias/全集门保持；inventory关闭交给runner并使用同一absolute closing deadline，work超时与OSError区分。已指出47,363图元数据仍在文件遍历之前，旧0B库存不能证明fsync是唯一超时来源。4096行/1MiB同步块只承诺实际已同步前缀，不把尚未同步块称durable ACK。

这只是结构风险交叉讨论。尚未取得并全文核定对方新R1冻结源，不能作为其完整同行批准；两个源码包互不修改。

