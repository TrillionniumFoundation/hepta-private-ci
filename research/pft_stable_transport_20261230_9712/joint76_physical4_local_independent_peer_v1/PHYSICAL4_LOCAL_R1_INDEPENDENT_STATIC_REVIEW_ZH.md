# Physical4 会话本地 R1：独立静态终审

## 结论与绑定

结论：本次范围内没有剩余 must-fix；源码可以交由 Root 按既定精确请求进行一次实际准入。这里的“可以执行”是静态接线结论，不是运行成功、预算内完成或结果持久化的预报。

本报告绑定 TrillionniumFoundation/hepta-private-ci 的未引用 tree e5abd886fb024f84658f7e4bf9350b8301e4a4b3，前缀 joint76_physical4_local_v1r1/。父 Colab 准备 tree 为 e93896c691ef9a6853c47e760fe95cff96b34ab5；原 raw-retention tree 为 53596b5f98bb138067e634137cd9767fe8eb404c。

本审阅没有运行 Python、AST、编译、源码 import、prepare/generate/merge、测试、模型、solver、NPZ 解码、量化或云请求；没有读取本次四个科学输入的实际内容。本次计算仅为源码字符串比较、补丁复核及文本长度/SHA 元数据。

## 1. 已读范围及独立身份核对

已完整读取 706 行模板、完整 15,757 B 差分、15,582 B raw driver、9,288 B archive、7,145 B 协议，以及请求、输入清单、冻结清单、字节构造记录、delta 记录、输出界、README、准备状态和交付清单。已读取父模板、父 driver 与两层父 freeze，核对改动上下文。最终 entry 的非 payload 正文由精确模板展开复核，未执行它。

主要身份如下；完整清单见随附 JSON。

| 对象 | 字节 | Git blob | SHA256 |
| --- | ---: | --- | --- |
| 生成入口 | 158149 | 94632602e22bf82f24ce549181ba17d97b0b25ec | 43faac88c3fe8c426150515c634429c3109fe913f57fd753d79d1d4e4658246a |
| 模板 | 40838 | 38612dd54c2d13427e9922921360c4669cd5f5b5 | 0b055c6fb487e902484ca52d463b8c6c1e376024a625228a093989f67932e8b2 |
| 完整差分 | 15757 | b7454467ad06a6a64146feb3c8f54d91dfce778c | a929b81c165486c5a92ef37ec507946dd9ac3853f65c883ae9af36311cc93cda |
| raw driver | 15582 | d31b158f82a6bcadb7ea224a5dda7b62d7426f34 | a7ab160d125bc46cd491eb90392944a9dd3642db1ba168282b91c543087f2b78 |
| 最终 source freeze | 3923 | 3ea5b65ddff0d986440cbbeaaacee6bde15b7631 | b739167f8f6a7581e00f6e778e4f582da746a093886435d00847c2288b757519 |

独立补丁重放覆盖四个目标：模板 11 个 hunk、driver 1 个、raw freeze 2 个、bundle freeze 2 个；每一处旧上下文和目标全文均相等。五个模板占位代入后，完整 entry 与已保存生成件逐字相同，包括 117,199 字符的原 base85 字符串。本审阅未再解码该 ZIP；其 93,759 B / b8f89bc9b813f240e8431ec0ba73a5f3d4d1c6dc2d52a62aea611e7e7901c023、10 成员 / 92,529 B 解包身份来自固定构造记录，Root 另做的 ZIP 字节核验不记作本审阅执行。

已对本轮取得的 15 件 freeze 文本独立计算 UTF-8 长度和 SHA，全部匹配。其余六件没有在本轮重新全文逐值审数学或 hash 内容；对这些依赖及 archive 共七件，直接比较父/子 Git tree，blob 全相同：physical_replay、affine_actual_spec、ORIGINAL_SOURCE_FREEZE、FIXED_WITNESS_CAPACITY、raw_archive、INPUT_BINDING、cleanup。不能把这个版本差异审阅表述为重新证明整个原数学库。

## 2. 改动确实局限在本地环境与运输

原 driver 除一处版本 tuple 从 3.13.18 改成 3.12.16 外逐字相等；逆替该字面量恢复原文件身份。模板另两处版本门同步，原数学 core 和 cleanup 不变。

其余差异是明确的本地入口：固定已观察解释器、保留 --inputs 的 execv 参数、四个固定原名本地文件的读取/复制、对应 task/request/schema 与 runtime/cost 标签，以及嵌入 ZIP 和两层 freeze 身份同步。未改变 RHS、物理分块、数值门、通用 core cap 或 1 prepare / 4 generate / 1 merge 调度。

输入仍是原 AFFINE_INPUT、SCHUR_WITNESS、SCHUR_SUMMARY、OUTER_RUN_RECEIPT 四件，合计 2,880,097 B；没有寻找替代 witness，也没有根据本地输出重建它们。原 URL 只作来源记录。正常 provider profile 未被调用：normal_profile_applied=false；名称和数值只说明预算继承来源。结果只能称本会话 Linux 本地执行，不能称 Colab、WSP 或多主机验证。

## 3. 入口参数、文件身份与实际子进程接线

正式 request 的 executable 与模板固定解释器一致，argv 为 -I -B、该 entry、--inputs、固定绝对输入目录。Python 中 len(sys.argv)==3 对应 script/--inputs/directory，和 request 相符。缺 -I -B 时的 execv 保留原后续参数；它替换本 PID，不产生额外科学子进程。

输入目录必须为绝对、规范化后不变、非符号链接的目录，且路径字符和长度有界。每件只按固定名称打开；O_NOFOLLOW、普通文件、长度上界、读前后 dev/inode/size/mtime/ctime、实际返回长度与固定完整 SHA 均被核验。read 返回计数在后续 close/身份核验之前记账。create-only 副本记录 write、flush、fsync、close，再读回并核原字节。缺件、错 SHA、读取变化或准备超时均先拒绝，不能带缺失输入进入数学 child。

源码 ZIP 和成员身份在 Popen 前核验，源码、输入和任务输出各有固定目录。唯一 Popen 运行同一解释器的 -I -B raw_replay_once.py，输入指向刚核验的 assets，输出指向自己的 science，传入本轮固定 raw freeze SHA；cwd 是源码目录，stdin 为 DEVNULL，stdout/stderr 为 PIPE。driver 通过明确文件路径先加载 affine_actual_spec 再加载 physical_replay，不依赖 -I 已移除的脚本搜索路径。

raw freeze 的额外环境说明不改变 driver 验 schema/files 的接口。child 对其约定六件执行依赖核前后身份；owning outer 则独立核完整十件 bundle，未把六件与十件名册误比较。所有 reply 使用同一新冻结 context；没有混入历史回执。

## 4. 调度、资源和 UNKNOWN 边界

静态可见调度保持 prepare 一次、四个既定 block 顺序 generate 各一次、merge 一次。未增加 solver、候选、模型、网络请求、NPZ 读取或 RNE。

父 CPU 220/230 s、AS 512 MiB、FSIZE 32 MiB、NOFILE 128；child CPU 120/125 s、AS 256 MiB、FSIZE 8 MiB、NOFILE 64；CORE 0、单 affinity、nice≥15 原样保留。AS 不是 RSS 保证。准备 30 s、child 150 s、owning alarm 175 s、cleanup 最多 5 s/1000 poll、drain 2 s、后读 20 s、pack 40 s 以及成功前 elapsed<595 s 均没有扩限。

wait4 观察成功后仍复核 child deadline，不能把 cleanup 期间取得的迟到终态当预算内通过。完整成功要求实际 exit0、stdout/stderr 双 EOF、无错误及原科学门。Popen attempted 但无 handle 或仍无终态时保留 UNKNOWN，whole CPU/RSS 为 null；不把未知启动改写成未执行，不自动重派。未 attempted 才可记 child CPU=0。

父段成本是 self 的阶段观察；child 使用完整 wait4。多个同 PID 阶段与包含性记录不能盲相加。父最终字段截止 OP 序列化/写入前；科学 TRACE 的 io 截止其自身 store_raw 前，不能声称包含全部 TRACE/STATUS/stdout 后续 I/O。外部 executor/service 成本仍未知。

## 5. 完整原文归档与失败保持

owner 不只接受一个 completed 字符串：它核 prepare/generate/merge 的 attempted=returned=validated、完整四 reply、merged、共同 context、source/input 前后身份及原科学核验布尔。仅完整 4/4 才给相应精确重放结论。

实际归档路径由模板 pack_owned 执行；raw_archive 的 FILE_CAPS 被复用，未把一个未调用的打包函数当实际生效。成功保留 common、四 packet、四 reply、merged、TRACE/STATUS、四原输入、源、source ZIP、准备/父 intent、owning receipt 与日志。未知活目录被隔离，不能在仍可能写入时把快照标完整。

每份 raw reply 正常留存门 3 MiB，原 core 通用 cap 8 MiB 不改。若固定 token 界失败但 core 已返回合法上界内原文，driver 将完整 bound_failed 原文保留并立即停止，不继续后续 worker 或 merge，也不改成摘要。没有采用已弃用 hex codec。

固定容量记录给出归档上界 30,274,145 B < 30 MiB，加 OP 最大 524,288 B 后为 30,798,433 B < 32 MiB；不靠压缩率。模板继续在写前实施单件与总量门。这是固定来源前提下的静态上界，不是本次实际字节测量。

最终完整 OP 文件与 stdout 分别尝试；文件失败会标失败、重新编码再尝试完整 stdout，flush 失败非零退出。无仅 hash 的删减 fallback。普通 OS 异常文本采用既有有界投影和有限样本，不能宣传所有外部异常正文都保留；fatal kill、磁盘故障及工具收取失败仍可能产生 partial，须按实际原回执说明。

## 6. 准入与结论限制

本轮不存在要求修改原核心、增加资格或重跑旧科学的静态问题。Root 后续仍须用本次固定请求检查真实解释器、输入/源码身份、完整 wait4、双 EOF、四原回复与共同 merge、实际归档 SHA 及终态。没有这些观察不能提前宣布成功。

物理块是共同参数坐标下的四个串行数据分块，本审阅没有验证四主机通信、WSP 投递、跨运营商部署、模型 active head 切换或任何速度比。旧 UNKNOWN 与本轮相互独立，未被关闭或重放。

本审阅产物只新建 Git 未引用对象；不修改任何已有源码、commit 或 ref。
