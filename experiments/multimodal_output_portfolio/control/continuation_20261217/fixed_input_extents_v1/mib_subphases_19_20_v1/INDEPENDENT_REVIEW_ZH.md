# EPIC19/20 一 MiB 子阶段与 e266 配置扩展：独立窄审

结论：两项均 PASS_STATIC_WITH_ACTUAL_TRANSPORT_REQUIRED；无本范围剩余静态阻断。此稿没有接收或预测这些新请求的成功结果。
工作范围只有 Git 原文、JSON/整数/hash 与文本正反重放；没有 AST、import、候选执行、HTTP/H、媒体读取、模型、测试或 ref 操作。
此前共享核心 peer 为 4b21b0a999c69726a3ff830a90ac899bb47e7b02，本稿保留其失败出版、真实权限与后续 assembler/P 边界。

## 1. Phase19/20：完整新源与 19 块差分

新源 b6a3d12f5ab4b08c7f5980ae82b023eee6f7a8c1，377 行 / 22,424 B，SHA256 663a81c365ff24c030e9d46a9d026f6d306873af7c632d8278324b7fb43962f8。
DELIVERY 0f76922a7dc8added2b3ce3a4c9bb139ebb9534a；协议 a5b02fe597746aa38e51c989e8c4cf1e6037782e；差分 8d61a1f9941bab56825f0ce75d604db2c9e9b13a。
完整 377 行与协议均已读。19 处替换正向得到新源，逆向逐字恢复 630996a99244305fe210ffe8b5208ba0437436b9；need/failure/encode/frozen_producer 四函数保持原字。
transfer_part、assemble_extent 全文与已审 fc27b10df397aba2643c424a0d1f2f08b0f0a535 的一 MiB 版本逐字相同；没有另改 HTTP、部分写入、完整盘 SHA/stat 或失败保存算法。

| 子阶段 | canonical 范围 | GET 数 | 正文 B | 新 part+canonical B |
|---|---|---:|---:|---:|
| 19/1 | e277…e284 | 62 | 64,782,738 | 129,565,476 |
| 19/2 | e285…e292 | 64 | 67,108,864 | 134,217,728 |
| 20/1 | e293…e300 | 64 | 67,108,864 | 134,217,728 |
| 20/2 | e301…e305 | 40 | 41,100,078 | 82,200,156 |

从完整原计划 8e79b282d38ca272c06632b23b1fc5e020213cd4 独立重建四切片及全部230条 range，计划每个字段相同；29 canonical 无遗漏/重叠，恰为原两 phase 并集。
短尾只有 e280_q5=819,602 B 与 e305_q7=205,614 B；其余为 1,048,576 B。总正文 240,100,544 B、新存储 480,201,088 B，不变更原视频或目标集合。
四 BINDING 分别 893414db5d1635fb862ecf3c5d9884709160b5f5、8b8883c71aa37455e95ff1ab8445aa37742a69ab、844e790c80fe87a2fadb41e051d4c553dd58bc75、182fd9db4618288915fb82a45ab10b2e8771bc4b；四实际 PROCESS 原文、stdin/SHA、source SHA 与唯一请求 identity 均核对。
每次只选固定 (19,1)/(19,2)/(20,1)/(20,2)，以原 phase 的位置切最多8项，并核固定 count/body/GET 三元组；不从调用者接受任意 canonical 列表。
selected_phase 保完整原列表，selected_subphase 保实际切片；receipt 的 complete_original_phase_here 永远 false，成功子阶段不能冒称整个原 phase 成功。
两个旧输出目录前后不存在只作有限观察，不能证明历史从未执行；新目录 exclusive mkdir，未读取旧 partial、不改旧失败/未知记录、不自动启动下一阶段。

## 2. 真正增加的累计预算

ROOT 已明确批准四个新阶段各 900 秒，累计 outer 上限 3,600 秒；原两个阶段合计 1,800 秒，不能称总时间预算不变。
每阶段仍共享 checkpoint840、1 GiB、CPU100、nice5、2网络线程、socket20；四阶段总 checkpoint3,360 秒。跨任务并发由 ROOT 调度，脚本仅保证本进程两线程。
每阶段总 metadata1 MiB、单件/receipt256 KiB、source/stdin65,536 B 保持。四个子阶段分别预计80/82/82/55个完整成功文件，是结构计数而非任意未来 HTTP 异常字节均能出版的保证。
原所有206/强ETag/Last-Modified/Range/编码门及正常代理/TLS保留。每片一次 GET，无 retry/HEAD/200回退；部分成功保留，canonical 仅在所属所有新片完整时拼接并全盘核。
checkpoint不是硬时限；硬杀、磁盘或出版上限仍可能缺末 JSON。空闲盘观察不构成 lease 或预留；未来完整视频 publisher MD5 和实际H终态仍须另收。

## 3. Phase18：仅真实固定配置扩展

新源 3b635188abb806bb553a347c40689cf29eec8c6a，518 行 / 38,638 B，SHA256 a8992a5bd85d717ec23ef23c5e4b99cedf3eb4d5cd681935f7f7ce85d3f9e743。
DELIVERY 1ad4dfad35842816774944460e77709dbc162803；协议 cf7978767baf37fd13ddc6d45133a5a17573539e；差分 b8812f50409f9d0e4276754453309aa249e3643c。
四替换只改变 docstring、新 source flat 路径、PARENTS 新 phase18 与 REPAIRS 新 epic18_01。正反重放逐字恢复 fc27；从 def need 起全文相同，旧五父配置及四恢复配置逐项保持原值。
实际失败来源 DELIVERY 1e580d7eb7ca4161c03bb5388e9ad725158a3b93；208,871 B receipt 5d9e303876d3f864f27e0175152282d307445f8f 与正常 failed/exit2 status b16d4bbaefc3d54f9c171c333cb63a57d7e8f567 均独立读核。
父 job 为 1a28b906e1f-774e-68bf。唯一失败 canonical e266；四个 e266_p0…p3 全部 RemoteDisconnected、responses=[]、written_bytes=0。不是已观测403/429，也不是正文partial timeout；缩小请求不保证修复连接失败。
五份独立 extent/part record 原字均实际读取、长度/SHA相同，并与 receipt 中整行（剔除其自身 record_original_identity）精确相同；大整数原文未用有损 Number 冒充。
父阶段 reported written_network_payload_bytes=125,829,120 B，来自其他已完成块；此新配置不读取或复用这些旧 payload，也不把父失败改成成功。
新计划 06b6460c0933212f9d98f33fca654b1875d49db3、绑定 7cb0c73a88cc533139a56c3c0d3a9f9c55d94497、请求 b2bf62a04af03c8c50de61397000e9c2b35827e8 均实取核同。
e266 原范围独立重建为8个1MiB片，总8,388,608 B正文、16,777,216 B新存储；BINDING中的原status逐字同真实原件。所有函数、单次900/840/1GiB/CPU100和 metadata限额不变。
该源使用新 v2 flat 路径及 recovery_epic18_mib_01，不覆盖已stage的 fc27；之前四配置的新执行结果不自动归入此新源码身份。

## 4. Wrapper 与交付边界

两 CREATE 均实际读回为且仅为 host/path/data_base64/expected_version 四字段，expected_version=absent；base64解码源码SHA分别精确相同，没有旧不支持的 mode 字段。
新累计预算和新的 schema 都明示；当前 assembler/P 不因本 peer 自动接受这些来源，后续完整实际原件与 typed 映射必须单独核。
原失败/unknown及费用不补零，不据新准备件推出模型加载、64 bank、encoder、神经训练或完整 EPIC16 准入。
独立 JSON/文本核对原件：4c37bc85442a12b2e3211a0b6f20d3d7ab999bc1，5,780 B，SHA256 358d8159f79748ea93cc19407ac9575d2009ee5b3c01c79bcd4636253b0a60a0。
源/原件身份已经重新从 Git 读回核对；本稿并未启动任何数据传输或科学任务。普通 H 派发和真实产物接收继续仅由 ROOT 执行。
