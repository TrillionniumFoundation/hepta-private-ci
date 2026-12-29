# Encoder V2r4b 实际成功与只读交接

实际 normal 作业 `1a2b4e3cb43-d253-36c8a` 已 succeeded / exit 0 / complete / durable。
冻结源码为 441 提交 `201f25288362cef2a6ec49e26c77b6c68ea84289`，源清单
`b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1`。
本交接没有启动新的模型、pooling、生成、训练或目标读取，也未改动原源码/原输出。

## 实际结果

原失败生产者完整返回 30 次 processor、30 次 model、29 次 pooling。此次原字复用了
29 对 F32 raw/unit；第一个新操作仅对旧完整第 30 次 model 返回执行 pooling90。
之后实际新增 34 次 processor、34 次 model、34 次 pooling，故本次为 103 阶段，
其中 processor34 / model34 / pooling35。最终 16 行×4 模态共有 64 对原 F32 输出。
旧 118 个命名返回与新 139 个命名返回合计 257；没有重复旧 29 对的模型计算。

新文件中 250 captures、105 events、355 frames 全部封口到 45 个已确认组，
没有待确认帧、开放帧、storage error 或 logging error。全部 64 对输出及其原输入、
每个模型返回与 pooling 的来源身份在 `EMBEDDING_MANIFEST.json` 和
`SAVED_RETURN_READBACK.json` 保留。该实际 frozen reader 已完整展开两生产者的原件；
这次独立交接在本地重核原控制与身份，没有又执行一次 tensor pooling 或模型。

旧作业仍为 FAILED。第 30 次旧前向的实际 hook delta 原件未保留，因此仍为 null；
不得将源码预计的 vision1/language1 写成测得次数。新 suffix 实测 language34、
vision17、audio9，完整数据集 hook 数目仍明确不是全部观测。

## 控制、归档与独立核验

26 份冻结消费端所需控制共 718652 B，已逐字取回并对照原完整清单 SHA。
实际 SOURCE_AFTER 的 52 项与已发布源清单及共享本机冻结源逐字相符。
desktop 根的实际 ROOT_ACTUAL_PUBLICATION / INPUT_BINDING / REQUEST / START
也分别完整取回；执行时消耗的授权和输入与这两份根原件完全相同。
正常状态原文为 736 B、日志原文 9509 B；stdout636 B、stderr2397 B。
stderr 是模型权重加载进度，完整字节保留，没有以空 stderr 作为成功条件。

完整 ZIP 为 104537823 B，SHA256
`a7b80f23991f7daf032378ccf1e0e262dcf83eef7a2faee0d370704f333b305f`。
原 runner 的完整逐成员 SHA/CRC/EOF 读回通过，297 个成员（296 原文件加整清单）。
本次又以正常 `h_file_info` 独立重算整个 ZIP SHA，与原 receipt/stdout 相同；
没有把这次整文件重哈希误称为新做了逐成员 CRC 或 typed expansion。
当前完整 `RETURNS.frames` 为 100426478 B / 
`e7cc2428cfc1c48ea7045fa36ea4505f4d3857cabbf653729fabcba1a29f54af`。
原结果目录没有新增任何后处理文件，正常流副本写在 owned 父目录。

只读检查 V1 曾错误地要求 pre-asset-hash 的 `finish_suffix` ledger 与 finally
posthash ledger 的整个 timing 字典完全相等；唯一实际差异正是 later
`final_actual_asset_hash` 测量行。原检查源码/失败报告保留，新 V2 只允许这一明确
时序差分且核全部操作、原计时、身份和计数相等，最终 703 项控制条件通过。
该检查器修正不是科学失败、科学修源或数值重跑。

## 实际成本及适用范围

PROCESS 墙时 508.261191497 秒；normal 创建到终态 534.125 秒。
suffix 整阶段墙时 475.834549214 秒 / CPU378.080113179 秒。
实际 34 次 `invoke_model_forward` 合计墙时312.352148526秒 / CPU306.902874020秒；
完整最终进程 user CPU340.918713秒 + system55.577497秒，RSS峰值5098606592 B。
group fsync45次合计6.171900439秒、组读回1.331835689秒；这些是实测分层时序，
嵌套项不相加，不把全部墙时归模型，也不据不同旧/新工作量声称同任务加速倍数。
原1200秒 work/CPU、1470秒 normal 合同未提高。

## 下一阶段

`GENERATION_INPUT.actual-pins.pending-root.json` 只填真实 26 控制、source52、
normal 原路径/字节、完整 ZIP 身份与已接受 d891 原 owner；8 个 root 成功接受字段
仍为 false，保留给根独立核验后填写。本交接不自行授予 generation 权限。
已冻结 Generation V2 的 53 源不变；其 300/330/450 秒合同不变，逐帧同步成本风险
仍在。V3 grouped-storage 适配只是另目录未冻结源草稿，尚未完成、未执行。
无论后续采用哪个存储版本，都须完整封存48 bundles/192硬payload并读回，之后
才能开放 private targets。当前 target reads 为 0。
