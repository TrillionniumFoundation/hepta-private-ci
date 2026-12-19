# Wheel39 固定 wheel 传输与安装准入独立静态审阅

## 结论与范围

结论：修后代码在本次范围未发现剩余静态阻断；可交 ROOT 结合实际 host 准入决定唯一正常请求。本结论不表示当前旧文件仍在、287 次请求可在窗口内完成、39 包已经安装，或任何模型/encoder 已通过。

本次完整读初版 child 193 行、parent 498 行、协议全文；修后 child 197 行、parent 499 行只含三处精确替换，已逐字正反重放。plan/input、来源闭包、PROCESS及四份原始观察均完整取回，并核对全部39项、287段及代码实际引用的身份字段；未把原依赖闭包中1067个兼容tag等未逐项解释内容称全文语义审计。官方pip24入口和pyproject全文已读取。没有 AST/import/候选运行、H 调用、下载 wheel、安装、模型执行或 tree/commit/ref 修改。

## 修后身份

| 对象 | Git blob | 字节 / 行 |
| --- | --- | --- |
| 最终 parent | `89988ff0a77aadd1f4a5c45ac26edacdc3ad92f3` | 29,914 / 499 |
| 最终 child | `df1ba9c641dd66fbd5b3ded000cf13ccc9b26cd5` | 9,667 / 197 |
| PLAN（不变） | `358477faba9bb725d0b38d639e3ab2ef65e094e2` | 117,709 |
| INPUT（不变） | `a879fed7f98100f310358ecdc72548ca240af4d5` | 306,604 |
| 最终协议 | `4e2ac353299bad6585c8badc2594d8c9803c44e9` | 11,871 |
| 最终 PROCESS | `3ab77321fae52cceaa0b8b5ba503dc9f575f53fe` | 358,944 |
| 来源闭包 | `169279eb44b0f81bebbbf1cb2925bcb97e7b859a` | 4,901 |
| 作者完整包 | `24421e8e52819e759521bf6402659e5255cd4275` | 7,275 |

最终身份与旧基线、请求、协议、全部独立检查由同级 DELIVERY 精确绑定。旧 child 273e3c95b7a5f43ce5f5f0014309e43c6d60782e / parent 826c3600b92a96c68b7d4aa6c55bd86af3b915c5 保留为历史，不作为修后请求来源。

control 交叉审阅提出的两个失败路径已修复：分段记录 save 自身异常时设置 ABORT 并再次抛出，避免该异常绕开后续排队项的停止门；共享安装窗剩余值须为正才启动 04_install，删除对已耗尽窗口使用 max(.01, …) 的做法。第三替换仅为 parent 的 child SHA 级联。其余 HTTP、范围、费用/资源口径及科学范围不变。

## 来源、287 段与复用

固定 39 个唯一名称/版本/文件名：19 项旧完整 wheel，4,124,324 B；20 项新网络 wheel，285,651,470 B；合计 289,775,794 B。新网络集合精确分为五个旧缺件 51,226,441 B，以及原14个复用 distribution 加 pip24 的 234,425,029 B。

我独立从20个文件长度生成每段闭区间，与 PLAN 全287行逐项同；实际是280条 range GET和7条整包GET。每个文件首段从0开始，后段首字节等于前段末字节加1，最后一字节为 whole_bytes−1；无重叠、缺口、重复ID或超1MiB段。Torch188段；所有段总字节等于20个完整文件总量。

39项身份均对回实际 metadata 或原依赖闭包：完整wheel SHA、URL、版本、内部METADATA bytes/SHA与依赖串。所有URL仅固定公开HTTPS官方host，无query/userinfo；本次没有新做live HEAD或GET。四份嵌入原字符串与正常Git全文逐字相同，未对纳秒stat数值做JSON-number回写；独立检查以原十进制token保留大整数。

19项复用仅来自观察记录中 state=verified 的固定路径。生产候选再次读取整个旧wheel，核完整SHA/大小/原stat，再核新副本；缺失或改变即失败，无下载fallback。我未重新读取desktop上的这些文件，不能把旧观察视作当前租约。

Torch和Torchvision的强ETag/Last-Modified及完整长度来自两份固定历史HEAD原文，子进程发送If-Match和If-Unmodified-Since并核回包同值。其他包保持validator=null，不编造条件头，最终完整wheel SHA承担内容身份检查。旧HEAD的匿名cookie不重放。

## HTTP、落盘与安装前门

NoRedirect拒绝跳转，最终URL也须精确相同；大文件每段须206和精确Content-Range，小文件须200且无Content-Range。所有响应须唯一精确Content-Length、identity或无Content-Encoding、无Transfer-Encoding；每段只有一次 opener.open，既无重试/续传也无新阶段。

四线程执行固定队列。任何传输或记录失败设置协作停止标记；已在途操作仍可能到下一个检查点才退出。未完成、未尝试、流式前缀、完整盘验证状态明确分开。失败前缀的计数/流hash只描述已成功接受的写入，partial_identity_verified=false 时不是失败磁盘文件的独立身份。

成功段先flush/fsync、全盘重读SHA与stat，rename后立即更新retained_path；父进程须见child exit0、group_absent、全部287原记录和stdout/receipt相同，再独立读所有段并组装。完整wheel随后再读、再核SHA；39件及各自唯一顶层METADATA全部核过后才创建目标venv并离线安装。

## 期限与文件预算

PROCESS保持900s、4GiB、CPU100%、nice5。parent840s为共享命令/检查窗口；download至多360s，pip bootstrap与剩余38件共享360s，venv60/check20/layout10及验证同样消耗剩余父窗口。owned子进程组正常TERM/KILL清理有2s观察；不健康group阻断后续命令。五个生命周期函数与已读旧5f00bbb基线逐字一致。

360/840是wait与协作检查合同，不能把它们说成全部写盘/收件的严格总wall。最后身份收集和出版仍依赖900s外层；硬取消或元数据写入失败可能没有最终receipt。

继承RLIMIT_FSIZE必须在网络前容纳完整最大wheel196,253,677 B；完整wheel检查时再要求容纳每个安装成员，未提高限制。16GiB空闲磁盘只是瞬时观察。声明的4GiB/60,000安装记录、4MiB ledger和wheel解压总量门都有实际代码；它们不构成整个文件系统写入配额。

evidence/sources/download_records合计8MiB是final receipt之前的事后验收；final receipt另可2MiB。完整wheel、分段body、新venv不在这8MiB内。每段metadata256KiB和普通metadata2MiB均保留；超过门失败且不删除原件。

## 离线消费者与限制

官方pip24源码明确支持 python pip-*.whl/pip 入口。候选先验证其完整wheel与METADATA，再通过普通CLI，以本地精确hash/no-index/no-deps/no-compile安装；pip check、39 distribution、每个新RECORD payload及原14个RECORD对应内容、十个Transformers源和生成runtime_lock均有实际核对。

只在不存在的task root与精确目标venv创建新数据；旧V6 evidence/wheelhouse/model无删除或覆盖路径；创建唯一新venv会改变其父目录的目录项元数据，不能说整个V6父目录字节完全不变。普通系统Python hash只绑定binary，不能替代完整stdlib闭包。usage是最终元数据扫描/出版前采样，RSS两值不可相加，不能当整请求最后成本。

最终environment_restored仅表示候选的metadata/文件/pip-check门通过。ABI、模型import、encoder、P/E、自然数据科学均仍需要独立实际证据。本peer不延伸为这些验收。

## 独立数据检查与交付

本审阅形成756项自有纯数据谓词，全部通过：完整原字SHA/Git、39项字段、全部287段、整数覆盖/总量、原stat十进制token、五生命周期函数、三源码替换正反、六说明替换正反，以及最终PROCESS/两个CREATE载荷和闭包。检查数与作者425项分开；它不是安装/运行测试数，也不替代上述人工控制流审阅。

检查原件：`296c8dd09de58480d39f34f7ff3118829c14866c`（81,299 B，SHA256 `0ba7c88b1b89a26d372f21999f0d637d458fad18d45d7f3117d890d610d8a338`）。两个CREATE仅host/path/data_base64/expected_version=absent；解码全文与最终两源相同。PROCESS仅父SHA级联，原始stdin及限额逐字不变。

所有新审阅产物只通过正常Git create_blob保全并完整读回；本报告不声称已写本地文件。ROOT仍是实际staging/启动/后续处置与refs的唯一操作者。
