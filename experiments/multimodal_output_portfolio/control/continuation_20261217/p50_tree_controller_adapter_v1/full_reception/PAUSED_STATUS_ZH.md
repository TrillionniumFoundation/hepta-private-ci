# 真实 T56 原件接收：通道暂停时的完整保全

本交付是明确的部分接收状态，不能供要求全 22 图的输入打包器宣称完整。

- 56 件目标原件共 45,965,732 字节；53 件已完整接收并核对大小、SHA-256、Git 字节身份，合 39,755,004 字节。
- 22 图中 column_00.json 至 column_18.json 共 19 图完整，合 39,327,724 字节。另 34 件小原件完整，合 427,280 字节。
- 704 个预期图块已有 655 个有效块。剩余 49 块、3,130,583 字节；已验证成功的块无需重读。
- column_19.json 已收前 1,245,165 字节，余 13 块；column_20.json 已收前 983,025 字节，余 17 块；column_21.json 已收前 851,955 字节，余 19 块。其余版本、完整 SHA 与逐块序号见 TRANSPORT_PREFIX_AUDIT_00741.json。
- 接收器 741 次正常 desktop 请求中有 61 个原错误响应；独立纯数据重核了原请求路径、版本、块 SHA、连续偏移、EOF 与已完整文件 SHA，观察到的最大自身并发为 2。9 件 ROOT 原件不算本接收器新下载；11 件旧源码经过本次完整 file_info 身份确认后复用。
- 本地离线时未落盘的 serial121/122 已先保存在 Git 9e9cf3d38ff96415d40175e932bb1e00ef1abe19，恢复后才补落盘。此前未宣称它们已写入。
- 暂停后唯一正常 desktop host_health 返回 reachable=false、authenticated=false、status=timeout。缺图的三个真实 producer GitID 又各正常 fetch_blob 一次，均 404；未猜 ID 或重试。
- 本地派生的 transport_evidence.zip.xz 保存全部 741 个原响应和进度/错误元数据，774 成员；已完整 CRC/SHA 与有界单流往返核对。它是接收证据快照，不是历史未知远端 pack，也不是完整 T56 科学原件包。
- XZ 3,281,972 字节，SHA-256 032a5a2a1a14dee13e47a9da492a46deba7bef13de9d71f8bb4bc27e77c83224，正常 Git 创建确认 f2cef4d21a5073eb7420bbe44e3e5c12cd6d34c3。其 binary Git 全文回读未做；本地完整字节及标准解压往返已核。receipt 内 raw ZIP GitID 仅计算身份，未上传该 58 MB raw ZIP。
- audit_saved_originals.py 是准备好的完整 56 件保存数据审验程序，尚未执行；它要求全命名空间齐备，再核原媒体字节、保存的计数/叶 law/原底线汇总与原资源、终态字段。它不导入归档源码、模型或 codec，不计算新 exp/log/DP/LP。
- 原科学 b5fc 的成功和原接收 pack b658 的历史 launch_unknown/fence 状态分别保留。接收器没有启动任何新 H/科学/远端打包进程，没有更改源码、参数或 ref。

共享本地完整图目录：
/workspace/scratch/722d298732ac/.audit_tmp/p50_tree_controller_adapter_v1/actual_reception_complete/run_01/graphs/

恢复前须先取得正常可达性证据；随后仅按原 desktop 路径与固定 version 补三个缺图的剩余偏移。全 22 图齐备之前，不能将本交付标成完整输入。
