# 直接 QR 候选 R2：独立修订终审

## 结论与冻结身份

**接受 R2 的一次固定任务执行准入；初审列出的四项阻断已闭合。** 这是静态准入意见，不是科学运行、资源测试或字节等价已经通过。候选可能与参考不同，必须保留该实际观察。

R2 source tree：9bf76db42fb9af2adfb788dd11aa72468690ffd7。
driver：10,967 B，blob 633f445fec08ffab0918502d352480f3665c32b0，SHA256 d1cb16269be9c63306748dfe2ec607d5b69b3238c2c8d980721131453e5769b6。
outer：11,516 B，blob 7c60bf589500d9c376d30e1bedac42544e8945d7，SHA256 a41e8f9501dc71f5a974920061046b7bc3d48392cf06b8875e1f4b27a4b7efdb。
freeze：961 B，blob 14531ff6e3ea51661f854afa76d15bcee1b6ff09，SHA256 ef17e679fef01044df2b6e8fa3ea2f7cb86215f77b3d842d1e60ebe80971f0c3。

原 V1/R1 初审及其必修记录保留在 tree d636445f8af315b20a4b709e7d970d7fa1b443ac。本报告不覆盖原历史。已全文阅读 R2 outer、driver、原字节 cleanup helper、协议及新增/更新元数据；四个 source/protocol/helper 文件与 freeze 全匹配。两个 data blob 保持原身份，未读取或解码其数组内容。

## 1. Owned child 生命周期与完整费用

R2 将手工 fork 路径替换为 Popen(start_new_session=True)。获得 Popen handle 时，setsid/preexec 边界已完成；固定 child 不另行改变进程组，原 fork-before-setsid 的 killpg 窗口已从有 handle 清理路径消除。

正常与异常路径都进入 finally，并调用固定 5292 B/SHA68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2 的 cleanup_child。其有界 poll、kill 和 wait4 保留终态及 usage；没有将 helper 的 finalize_cost(None,...) 用于推定完整费用。

启动已 attempted 但没有 handle，或未确认终态时，R2 显式记录 unknown，whole_child 的完整 CPU/RSS/wall 为 null。不会把 no-handle 分支当作零科学执行或自动重派依据。正常观察在 wait4 返回后再次核 40 秒门，晚观察不能批准成功。

已收到的 observed_wait4_usage 在后续源检查、输出验收或 inventory 失败时仍保留于 R；whole_child 取该已观察直接子进程费用。清理占用的 elapsed observation wall 与算法本体时间分开解释。parent_cutoff 仍明确不含之后 receipt/stdout/exit。该程序不能承诺进程硬杀或无法记录的资源耗尽后总有完整 Python JSON；未知结果须由正常外部执行环境继续保留。

## 2. 有界读取与持久化结果验收

outer 的 source、freeze、RESULTS、日志和候选读取均改为显式 cap，并核 regular file、NOFOLLOW、前后稳定 fstat、大小及适用 pin。freeze 的期望 SHA 来自入口参数，execution source roster 固定，最终 source_before/source_after 必须一致。

outer 不只相信 child 内存中的 equal 布尔值：它实际读取落盘的 1536 B F32 候选，与已经绑定的参考 bytes 再比较，并核 child 状态和两个 identity/reuse 布尔值一致；两份 F64/F32 文件还分别核 3072/1536 B 和报告 SHA。缺文件、少字节、错误计数或不一致状态均不能批准。

范围澄清：上述显式 read cap 结论对应 outer。driver 对自己刚产生的两份固定小文件仍使用 read_bytes；其运行范围受 child FSIZE、固定文件名和 fresh 输出目录约束，不能将本意见扩大成“每个内部 Python read 都显式携带 cap”。/proc 线程状态读取也只是运行时诊断。本次不要求为这些已限定本地读取新增科学运行或通用框架。

## 3. 部分工作与成功门

driver 从开始就挂载 QR、triangular solve、构造 matmul、残差 matmul 的 attempted/returned/validated，及 F32 cast 的三项词计数。调用前后位置正确；solve 和 residual 新增 shape/finite gate，不改变数学任务。普通失败可保留已完成部分，进程被杀时不假称内存中的部分计数已成功落盘。

outer 要求四类操作各 attempted=returned=validated=1，cast 三计数均为384，并核 model/old solver/checkpoint 为零。仅退出0或仅写出小于完整候选的内容不足以通过。completed_different_reference 仍是完整负观察，不是候选存储合同成功；只有全部384词相同才允许已限定的字节继承。

## 4. 数学及原输入未改变

R1 已修的规范 finite F64 hex 解码保留。X 按 old32/teacher12/exposed32 拼接，B 的 teacher 增量放32:44，pivoted QR 与 R.T 下三角求解、Delta 和绝对 P+Delta 均未改。参考未进入数值构造，不存在替换不同词或自动再跑分支。

此前源码和 SciPy 1.15.3 官方 API 的数学审阅继续适用；R2 没有重做228条严格有理等式。F64 残差/半能量仍为诊断，不能替代原严格证明或新增 native 生成结论。单次候选构造费用也不能作为与全证明型精确 Schur 完全同工作负载的速度比。

## 5. 审阅与实际状态

执行命令须由根线程绑定本 R2 outer 和 freeze 的完整 SHA，并使用其规定的隔离父解释器入口。环境和包版本门可能使真实运行拒绝；没有预判资源或字节比较必然通过。

本审阅执行计数全部为零：无 import/AST、数值 QR/solve、cast、数组解码、模型、资格、云或旧任务重放；没有修改作者源、commit 或 ref。该接受意见仅支持父线程继续其既定的一次准入流程，实际结果必须另行报告。
