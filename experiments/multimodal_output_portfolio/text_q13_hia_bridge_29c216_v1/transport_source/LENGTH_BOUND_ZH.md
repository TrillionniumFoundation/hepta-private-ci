# 固定 Q13 workload 的文本长度与四批传输

## 仅由已冻结源码得到的长度

输入资格的 `qualification.make_workload` 与 `q13_io.encoded` 写紧凑、排序键、无空格 JSON，并在末尾加一个LF。case函数名固定为 text_q13，六个 arguments 和一个 returned value 都是十进制 unsigned u64 整数。本文未生成或量化任何实际 workload。

一个case的固定标点/键/字符串部分为88字节：`{"arguments":[` 为14；六数之间五个逗号；`] ,...` 的真实无空格中段 `],"expected":{"status":"returned","values":[` 为44；末段 `]},"function":"text_q13"}` 为25。总计14+5+44+25=88，另加七个整数的十进制位数。

对一般u64，每数至多20位，所以每case至多228字节。n个case的整份 workload，包括case间逗号和末尾LF，为

`length <= 89 + n*(228+1)`。

因此n=376的一般上界是86193字节。利用文本桥更紧的输入范围，四个packed字各最多20位，signmask最多5位，meta最多11位，returned u64仍最多20位，每case至多204字节，整份仍可达上界77169字节。两种上界均超过 hia_artifact UTF8 的65536字符门，原两份376不能保证直接文本导入。这里只是上界；没有断言未知实际文件的长度，也没有运行资格查看它。

所有token都是ASCII，所以本格式UTF8字节数等于字符数。它不能通过把u64转JavaScript Number缩短；那会改变值。将u64写成字符串也不能满足原integer schema。

## 根选定的最小固定方案

保留原两份376文件与资格原件不变。每行按原顺序分为 `[0:188]` 和 `[188:376]`，共四份188。不得按实际长度改变分批点，不丢case、不重排、不重新求 expected。每份仍是原 workload.v1，warmup=0、repetitions=1。

一般u64上界为 `89+188*229=43141` 字节；文本域可细化到38629字节。完整base64传输文本的一般上界为 `4*ceil(43141/3)=57524` 字符，也小于65536。base64是完整原字运输方式，须恢复JSON原字后作为实际workload；不能把base64字符串或decimal-string映射冒充正式整数JSON。

四份合起来仍是同752case，不是新增资格样本。执行工具请求数可能从两次变为四次，这是运输/执行批次数变化，应由根实际协议分列。原一次纯数学资格与97成员源不改。

本实现不用未经核实的path加载接口，也不选择HIA服务profile。若以后根取得正式path-based加载合同，可另作同字运输方案；这不属于本包。
