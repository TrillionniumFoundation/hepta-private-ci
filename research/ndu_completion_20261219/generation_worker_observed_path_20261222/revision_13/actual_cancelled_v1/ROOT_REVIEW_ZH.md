# Worker v13 取消后的实际结果

任务 `1a2ae7d222e-d253-28ba2` 的权威终态为 cancelled，退出码 −15，未超时，终态完整持久化，stdout/stderr 均在 0 字节 EOF。原任务不重放。

源码准备已成功，原音频 fixture 已按固定补丁安装。保存的全树清单包含 10,461 文件、110,392,201 字节。当前这次执行的 6 项 profile 测试通过；随后实际编译已启动，留下 1,380 条完整 JSONL 记录，但没有 build-finished 或 compile receipt。其余 34 项没有本次运行结果，不能合并旧运行或记作通过。

完整回读并保留了 11 个原始文件。较大文件使用逐段 base64 无损运输，逐段与整文件 SHA256 均核对；ROOT_OBSERVED_OUTPUT_TRANSPORT 是 Root 的读取清单，不是缺失的生产者 OUTPUT_MANIFEST。RESULT、OUTPUT_MANIFEST 与 compile receipt 均经显式读取确认为不存在。

部署中的 runner 源码只在 SIGTERM/SIGINT 信号处理函数设置取消标志。本任务的取消请求标记未找到；该观察不足以确定发送者或部署代码版本。原 systemd 单元查询为 not_found，不扩大为全部后代进程已消失。Root 未调用取消或向不可归属的进程发信号。

后续验证必须使用新的独立输出与任务身份，承认 fixture 已安装和编译可能留下缓存，重新产生完整的当前 40 项结果。
