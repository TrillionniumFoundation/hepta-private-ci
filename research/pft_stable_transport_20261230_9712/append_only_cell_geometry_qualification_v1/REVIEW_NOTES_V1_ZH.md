# Append-only 24-call 资格：静态准备说明

本包不是执行结果。原 core 14896 B / SHA256 72265114a911bccc5b219481747ea9888d2acc27a61bb5476ac76b1cfb19f2ee 保持原字节；harness完整嵌入同一source，实际运行时先核长度/SHA及base64规范形式，再compile/exec一次。未修改原1200000操作cap、128bit门或任何几何算法。

Root给出的24调用按原顺序完整落实为10次返回、14次预期GeometryError拒绝。所有预期半径、错误码、generation和极值来自手算常量；没有用生产函数重新生成expected。此前成功propose的完整提案被用于后续集成调用，再作指定字段篡改，以检验真实receiver入口。没有重做旧suite。

硬操作边界通过外层sys.setprofile实现：只识别已核core的op代码对象，在每个primitive进入前检查本次admitted<2048及此前累计+本次admitted<65536。没有替换op函数、修改module globals或伪称原core自己的1.2M门已变成2K。profiling回调、JSON、hash等工作不属于core primitive账本，但实际计时包含这些开销。已有非空profile被拒绝，不覆盖别人的hook；每次调用后恢复原profile。

全部fixed state都只有一个旧Cell。极值propose至多1024个主要操作；此fixture类别的两proposal合并至多1189，均低于2048。24调用粗界49152也低于总65536。57轮极值由两个中心全为±2^24、旧R0、D=2^57给出，预期最大整数平方半径是2^57−1。HIAcapfalse必须保留，不能把研究几何成功写成现有HIA可直接采用。

source中的context与patch digest均为带TEST_ONLY前缀标签的SHA。1536只是schema要求的声明大小，**没有创建真实patch，也没有声称这些标签digest是1536B权重载荷的hash**。任何结果不得交生产adoption。

每call记录完整result（内含原trace）或确切GeometryError+trace，输入bytes在调用前后分别hash。失败源/call记录留在同一报告，不自动重试、不跳过后再补“通过”。最终成功还必须有外部权威exit0；报告正文状态不替代整个进程终态。stdout只写一次，flush失败不重复输出；超出131072B时只能报告失败和完整报告未能保全，不能假称full retained。

child只报告body snapshot CPU/wall，明确不含最终serialize/write/flush。whole-process CPU/wall/RSS由Root的正常ROG监督记录；若不可得保持unknown/null。harness不创建子进程，不读旧模型/query/patch，不写输出文件，不更改lease/profile/权限，不生成Outcome/CAS。拟资源上限在协议列出，Root可在准入时确定正常H请求；当前没有dispatch。

静态准备期间只生成源码、协议和身份、并核Git字节。没有Python import/AST/compile、harness/core调用、模型或HIA。后续须Root全文审阅本包后唯一执行。
