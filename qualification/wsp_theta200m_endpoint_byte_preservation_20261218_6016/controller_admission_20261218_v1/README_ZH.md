# Theta 原始端点归档：实际清单准入与离线中断

本批只保全已经完成的实验产物，没有新增模型、前向、梯度、Actor、DP 或候选选择。

原唯一 copier 已 exit 0，原始 ZIP 前后 SHA 相等。完整清单的实际准入也已 exit 0：2,734,099 B，SHA f27bc18a604c108f1d3ec0bd61abdbaa1b385e16e6f2e1ad71ec642ef4431cc5，冻结 749 批、4,493 页，覆盖尚缺的 2,247 个原始数据块。

第一项真实 sidecar RPC 返回 INVALID_ARGUMENT，原响应和 1,335 B 完整 envelope 已保留，receiver 为 0。随后两项编排在第一次本地请求保存时遭遇 CreateProcess / 502；源码尚未走到 h 调用，request/response store 也未建立，因此这两项实际为 0 远端读取。此前“两个在途读取”的临时描述据此更正。原本地元数据写入是否有副作用，仍须恢复后对账。

已验收量保持 176 / 2,423 块，即 11,534,336 B。158,747,076 B 的稀疏文件长度不表示下载完成；原完整端点 ZIP 的 Library 创建次数仍为 0。

合同保持：同原版本和 partial inode；不重读原 176 完成块；最多两个不同远端批次；连续三次读取失败停止新增请求，receiver 失败或未知立即停止；保留 64 MiB 本地余量。最终必须通过全部块、整 ZIP、固定 manifest 和两个真实 checkpoint 的完整 SHA，随后原 ZIP 只保存 Library 一次。

本目录的配置、准入请求、回执和 stdout 从会话对象恢复，SHA 与离线前实读 SHA 完全一致。未获得原文的 HIA 审阅只保留已知大小、SHA 和实际 Library 绑定，未重建猜测时间戳。preparation_only 的 v2 仅提议在磁盘调用前保留原请求、在异常处理前保留阶段，尚未执行或替换本次 v1。
