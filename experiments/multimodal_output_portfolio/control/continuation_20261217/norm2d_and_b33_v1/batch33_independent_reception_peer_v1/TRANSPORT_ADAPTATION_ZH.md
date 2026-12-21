# B33 元数据接收：H 运输或 functions 路线的最小适配说明

## 当前已封存状态

原独立接收器 receive_metadata.py：35,223 B / 580 行，Git 9ed28d7274195143e1bde1e956ca84568cde5d80；全文静态读完，未执行。静态报告 Git 32e14710548846c7c97cf4e22d2fd8b5cc885cee。B33 作者 DEL e75666042223888aba7793faa121160fcdda8aa7、全部40 payload、50原源码与7项前置均有明确不可变Git针。已完成的普通静态核对没有为B33增加正式覆盖：正式1593/1595，候选1643/1645。

新 INPUT 为完整具体的原 Library 路径布局，不是已发出的请求；其新 receiver 与作者 DELIVERY 用精确 bytes+完整 Git blob 绑定，未凭空补 SHA256。raw_read 本身会独立计算 SHA256 和 Git blob。ROOT可在最终控制包生成时增加由正常元数据取得的 SHA256，再单独冻结派生INPUT；不要宣称离线期间已经做过该hash。

## 完整消费集合

TRANSPORT_INVENTORY.json 逐件列出原路径、相对路径、bytes、Git和已有SHA。去重后99件、10,610,319 B；加本次INPUT 5,641 B为100件、10,615,960 B。7个context源已在40 payload中，不能再算一份。

| 类别 | 记录数 | Bytes | 重叠 |
|---|---:|---:|---|
| 作者40 payload | 40 | 3,185,501 | 包含7个context源 |
| 50个已获本批阅读信用的源码 | 50 | 762,263 | 独立 |
| context源 | 7 | 179,904 | 与payload同路径同身份 |
| 作者DELIVERY | 1 | 79,371 | 独立 |
| 7项正式前置/tree证据 | 7 | 6,547,961 | 独立 |
| 新独立receiver源 | 1 | 35,223 | 独立 |
| 新INPUT | 1 | 5,641 | 独立 |

前置包括完整9b849树、B32 CURRENT_COVERAGE/ROOT_REVIEW/DD25 coverage/review、已接收完整tree transition与其ROOT review。原始读图中的完整范围、被拒绝截断、替代段、partial notes、context、50下一scope及作者真实7646-check回执均在集合内。报告中“全部有Git针”指冻结清单的身份可追溯；本peer没有新取回所有10.6MB再执行接收。

原程序有缓存，最终还对全部已读输入逐字回读。两轮完整读取的静态字节量约21.23MB，低于原64MiB读取帽；这个字节估界不是15CPU/30wall实际运行保证。Git网络运输必须在接收计时开始前完成，不能把下载耗时藏进或移出原执行声明。

## H 路线：只参数化运输根，保留原来源位置

原程序常量LIBRARY为 /workspace/library-files/.scratch/hepta-private-ci-722d298732ac，raw_read限制所有实际文件位于该根，main要求INPUT位于固定PEER，且230–231行把三处保存的local_path与实际source_path直接比较。因此只替换LIBRARY这一行不足以支持不同H目录，直接改原JSON中的local_path则会破坏原件和pin。

最小独立版本应分开两个概念：

1. ORIGIN_LIBRARY 保留原固定Library字面值，仅用于核验作者/前置元数据中的来源路径。由相同已审relative path构造origin_source_path，三份原local_path均必须逐字等于它。
2. 新实际CARRIER_ROOT由ROOT预先固定INPUT与脚本所在目录双向绑定；所有open仅使用该根下相同relative layout。使用实际root继续执行regular、stable fstat、全文件byte/hash、postimage及exclusive输出门。
3. 只重绑本次INPUT中7项external路径、receiver和输出；不编辑40payload、原SOURCE_IDENTITIES/read notes/coverage/metadata回执或原源码。旧9ed源和本次原布局INPUT保留。
4. 以单独三处小delta、完整postimage、INPUT、真实H请求与原预算封存；ROOT先读，再唯一运行。没有H本机路径观测前，不猜一个已存在或可写的root。

原CPU15/wall30、单读8MiB、总读64MiB、总输出8MiB及全部数据断言保持。H carrier只负责运输和启动纯metadata；禁止导入/运行被审项目、Rust、模型、solver或科学源。

## functions 路线：数据断言可以移植，不能把normal fetch当完整接收

全部消费对象是UTF8文本/JSON/源码数据，原则上可从完整Git正文建立受限只读映射，再在functions中做独立字节/范围/集合校验。这样不需要本地文件系统，也不执行被审项目。但现有580行Python不能直接在functions里执行；需要另封一个纯metadata实现，并逐项证明其断言覆盖一致。

必须保留：完整UTF8字节而非JS UTF16字符计数；整文件SHA256与Git blob身份；与原bytes.splitlines(keepends=True)一致的行和范围字节；重复JSON键/非有限数/类型边界；172完整段、2零信用拒绝与4替代；50文件连续EOF覆盖；零信用context/partial；前置与50候选精确并集和所有旧row不变；四变更blob的DD25树证明；真实作者回执/失败历史与输入postimage。不能只比声称的总数、来源Git编号或布尔flag，也不能运行作者verifier替代独立逻辑。

当前functions没有现成crypto或TextEncoder全局，不能假称已用标准库验证了SHA。新实现若需显式UTF8/标准hash元数据函数，应单独审核其字节行为并以已有完整固定pins交叉核对；这只是普通完整性计算，不能降低任何原hash门。

纯Git内存输入没有inode/fstat；应明确用不可变blob/fullfetch与重复读取身份替代对应文件稳定性证据，不能声称执行过原文件门。functions没有已证明等价的process_time/RLIMIT载体，因此也不能直接宣称沿用原15CPU硬资源验收。若ROOT选择此路线，需新明确的有限输入/断言/输出和执行预算合同。原580行程序及其“未执行”历史不改。

这些都是静态方案。此次只生成清单与说明，不H、不执行receiver，不移动ref，不把B33候选并入正式覆盖。ROOT指定下一运输身份或执行器后再形成该路线的具体最小包。
