# HIA 已审来源的一次固定字节材料化

本包只把已经正常发表的 HIA generator binding 44 源及 Root 已批准 AUTH 放到固定位置。科学源码、冻结、15 项科学输入和 AUTH 的全部 bytes 保持原身份；没有候选 parse/import/exec、模型或 FFI 调用。本次成功也只表示材料化完整，不能替代后续科学 runner 的 Epoch、618 个 HIA 返回或其输出验证。

## 固定来源与写入范围

科学源 publication 为 `444c9cfed0c261c3a0f28e62a5388e2872bfa14d`；完整原 map 为 `81366697fe037e9a93e2fabf7768d341bda79f88`，本包原样引用。45 项写入的精确顺序、大小及 SHA 固定在脚本 SPEC 和 PLAN.source_spec。STDIN.json 只携带这 45 项的标准 base64；其完整大小773692 B / SHA c1ace4081e1b22ce4369a05b9d99d6789ca3a486aaef247667ee7e58443c31d6 固定在脚本，解码后总578515 B。

- Source目录：`/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_hia_binding_source_v1`，首次必须不存在，新建0700。
- AUTH：`/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/AUTH_at_hia_binding_v1.json`，首次必须不存在，原批准 blob `044d9f0bc706671cf2cba94aa12a1cbaa32e41ad`，19408 B / SHA956d7dc94cf691736cbf8a43b0e1c91a5ac7ab58ccc14745de3d73da947b0198。
- 科学 output：`/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_hia_binding_run_v1`，前后都必须不存在；本工具不创建它。
- 43 个 UTF-8 源逐字写入，另一个13720 B ELF只从原 base64还原。所有45文件都是普通单链接0600，不调用 chmod/chown 改已有文件，不加载 ELF。

AUTH 相对模板仅三个已有 Root 字段改为 true、true、固定publication；材料化器把它视为被pin的原字节，不扩展授权。新材料化请求自身由 Root 审阅后唯一派发。

## 前置和关闭顺序

先完整核验stdin与所有45个解码payload；然后沿绝对路径逐组件 O_DIRECTORY|O_NOFOLLOW 打开并持有既有base和7个科学父目录fd。source/AUTH/output均须absent。15输入每个完整pread、EOF、SHA和九字段stamp稳定，合计14817999 B。全部成功，再重查三项absence，才允许首次mkdir或文件创建。任何未知、短文件、超长文件、pin或metadata冲突都在首次写入之前失败。

新目录以0700创建。每文件固定name用O_EXCL|O_NOFOLLOW创建0600，有限写入、fsync文件、完整读回SHA与stamp、fsync父目录；新目录创建也fsync base。写入中异常保留完整已创建名前缀、实际写出长度、readback状态及当前pending阶段，不删除、不覆盖、不自动回滚。

关闭阶段再次完整读15输入，并要求同本次首次stamp；对每个已完整验证的新文件再作完整读取并要求首次readback stamp。新source完整44名库存及held/reopened父目录的dev/inode/mode/uid/gid核同，科学output仍absent。九字段stamp是dev/ino/mode/nlink/uid/gid/size/mtime_ns/ctime_ns，读取引起的atime不在比较中；本代码不要求O_NOATIME或CAP_FOWNER。

失败后的只读关闭仍使用原预算，任何不能完成的观察保留失败/未知，不改写为成功。物化器的第一项错误独立保留；后续read/close错误追加，不吞掉原首错。若完整JSON超128KiB，改为失败的紧凑前缀报告，保留每个已创建name/实际进度/首错/账，而不伪称完整成功。

## 明示预算

H120s、代码工作100s、256MiB、CPU100。显式I/O上限为stdin1MiB、请求读取40MiB、请求文件写入1MiB、stdout128KiB；256 open/close、1024 stat、1024 read、512 stdin read、45 create、256 file write、45 file fsync、46 directory fsync、1 mkdir、1 bounded scandir、32 stdout write。

在本地普通文件pread完整返回、stdin每次至多4096按满块返回、文件write完整返回的正常算术中：

| 项目 | 固定值 |
|---|---:|
| stdin bytes | 773692 |
| 源+AUTH bytes | 578515 |
| 科学15输入两遍 bytes | 29635998 |
| 正常显式读取请求 bytes | 31571388 |
| 正常读取返回 bytes | 31566720 |
| 正常 read 调用（含各EOF） | 534 |
| 正常 open/close | 233 / 233 |
| 正常 stat | 561 |
| 正常 file write | 45 |
| file/directory fsync | 45 / 46 |

短读/短写按真实请求先计费、按实际返回累积，并继续有限循环；若因此耗尽原帽就失败，不能凭正常算术扩大限额。所有报告中的预期数均是静态计账，不是已经发生的实际测量。stdout实际发送另有本地call/byte门；JSON中计数快照在发送之前。

这些I/O门覆盖本脚本显式os调用；不冒充Python解释器启动或stdlib内部自动I/O的完整系统跟踪。脚本仅核 /usr/bin/python3.14、3.14和-I/-S/-B，不宣称新做了原解释器与所有stdlib首末hash；后续原科学Epoch字节没有变化。H监督器是wall/memory/CPU外层。

## 与父材料化器的差量与结果边界

父为USPS最小v2 `e3217c9ec3aa8c8929d8dc9c1190787e233b287a`。保留固定stdin、严格base64、held nofollow dirfd、O_EXCL、fullSHA、fsync、前缀及首错结构；本任务改为新建一个source目录、44源+AUTH、15大科学输入的前后完整读取、显式分片和EOF预算、末次库存/路径身份、write-only stdout结果。精确差分和正反重构证据独立随包，原父及所有科学源没有被修改。

Held fd与O_EXCL不等于未知外部进程的全局互斥证明；只能陈述覆盖路径的准入及首末观察。进程kill、存储/机器故障或stdout传输失败可能阻止完整最终报告。任何不完整/失败都须核收原H及保留文件，不能以新key重跑来覆盖历史。

H_REQUEST.json 是真实 h_process_start 参数对象，source与stdin均完整内嵌，不经过shell。作者没有调用它；所有actual字段为null。Root完成源码审查后以该固定idempotency key唯一派发，并保留原job到终态和双EOF。科学run是后续独立请求，本包不会派发。
