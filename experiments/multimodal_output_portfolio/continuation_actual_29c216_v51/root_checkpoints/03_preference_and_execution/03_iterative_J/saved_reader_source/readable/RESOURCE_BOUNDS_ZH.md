# 固定资源与可检查上限

这是执行上限，不是耗时预测或成功保证。新读回工作10800s，单次关闭最多900s，
绝对11700s，正式normal12000s；CPU soft/hard10800/11700s，AS6GiB。
不创建子进程，无native/模型/codec预算。CPU soft同样先固定硬关闭deadline。
截止信号不可捕获退出124，最后stdout flush仍在同一deadline内。

## 输入、内存和输出

| 对象 | 固定上限或来源 |
|---|---|
| 完整生产者ZIP | 25GiB，最多200512成员，流式全SHA |
| 单成员 | 128MiB；生产者原64MiB门更紧，reader保留有界读取 |
| data生产者源ZIP | 固定5062445 B；783件，展开≤32MiB |
| typed scopes | 最多5：origin及至多两current/两trial |
| 全captures | ≤32768，逐scope完整check再全局求和 |
| 普通单图 | ≤8 parts，node≤2MiB，array/byte pool≤32MiB |
| 单raw CAS | ≤16MiB；每scope原CAS有向无截断解压/EOF/SHA |
| CAS缓存 | 每Retained实例96MiB LRU；这不是RSS上限 |
| 选中解码值缓存 | 每实例最多6个；语义连接还会持有当前row/node数据 |
| dense tuple | 单图≤128实例、≤1048576个词，完整展开 |
| metadata page | 64报告、每描述文件≤65536 B、原2MiB图门 |
| reader源 | 完整展开≤8MiB，单源≤4MiB |
| reader输出 | ≤2GiB、≤8192文件、每文件≤128MiB |
| reader输出ZIP | ≤2GiB+16MiB，全成员再读CRC/SHA/EOF |
| 现场free | ≥5GiB，覆盖2GiB输出＋约2GiB归档及元数据 |

解码内存包含索引、Python容器、当前/试验row引用、分页报告及临时数组字节。
不能把96MiB缓存说成6GiB以内的RSS证明；AS硬门与完整输入边界共同限制执行。
有限上限下若仍内存或时间不足，则失败而不裁剪报告、删除原件或补成功。
全归档先流式核一次SHA和所有成员，后按原图关系读取。每64个图检查报告合并成
一个create-only耐久文件，最多512个此类batch；尚未sync的batch不称durable ACK。
语义读取会重复解码部分原图，未引入未经准入的producer缓存优化。

## 有限最大数学保存关系

两current＋两trial时：32Linear、32pool、2共享J VJP原返回；56原native命令，
220callbacks，32C0，188CE cell及376rawCE返回，72bundle/288payload/72hard返回。
这些是原生产者已发生调用的保存计数，不是reader将调用的算子。
reader最多检查2×393216个F32落点、2×96精确点积block，整数位长≤4096；
不会执行Torch、exp、log、cubic、native或目标评分。源中按实际分支计算计数，
拒绝首提案时不要求虚构第二轮或trial。

## 安装与元数据入口

安装stdin≤1MiB、ZIP≤768KiB、展开≤8MiB、最多256源件。
安装工作240s＋关闭60s，正式normal330s，CPU240/300s，AS256MiB。
每文件fsync/full readback，新增目录末尾各一次fsync；最终全namespace/AST/原字核。
不复制大科学归档、不启动reader。builder60s硬截止，只读取metadata并写独立固定请求。
本包作者只运行stdlib源元数据/AST检查，没有运行安装器、builder或reader。
