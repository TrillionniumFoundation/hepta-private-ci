# 第 13 阶段实际部署与启动

冻结源 630996a99244305fe210ffe8b5208ba0437436b9，21004 B，SHA256 e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1。
首次普通 create-only 写入遇 SSH deadline，随后正常读取明确文件不存在；第二次同一 create-only 请求返回 written=21004 / size=21004、完整 SHA 与新 version。原始回执逐字保留。

后续 file_info/read_multiple_files 仍遇运输失败，尚未取得独立完整源码回读。本次依据正常原子写入的完整大小/SHA/version 回执和已审源码在任何 HTTP 请求之前的自身及输入哈希验证，以冻结 PROCESS.json 启动。此前“等待回读”的阶段记录保留；这里不能写成回读已经通过。没有改 host、路由、账户或权限，也没有重放旧阶段。

普通 process_start 实际返回 launched：job 1a28b16762b-774e-6628，request digest 5ac65b058aabfd230c657bdd4af0bfac46bad16983a4e8657a328bdd07c90faf。仅第13阶段，900 秒外层、840 秒工作截止、1 GiB、CPU100%、两下载线程；没有自动启动后续阶段。启动回执保存原始 JSON 文本，保留 u64 fingerprint 精度。

本记录只证明实际启动已获正常回执。终态、分片完整性、全视频 MD5/SHA、64 条 encoder bank 和训练均须各自实际证据。
