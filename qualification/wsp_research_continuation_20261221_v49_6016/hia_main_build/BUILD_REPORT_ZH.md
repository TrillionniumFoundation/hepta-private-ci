# 已完成：研究 MCP 主程序构建

本次唯一正常 desktop job `1a297b51ffc-d253-2e8d` 已 exit 0。仅从既有 723 源文件构建独立 stdio 主程序；源码复制/修改、格式化、测试、执行生成程序、原生编辑、模型和 DP 调用均为 0。12 源 owner 实现身份仍为 `9573c412241ad341b166d24a754659de182bcd1bbcbedba56a6bd9a10309e27a`。

实际完整 ELF 123,353,864 B，SHA256 `821b0496bf293ce562a70c02cd7cbbdcc4de3d11d8307b167ae874a6efe76246`；由构建器完整复制并回读，远端只读 file_info 再核同 SHA。原 ELF 保留在远端，尚未声称本地完整取回。

完整 Cargo stdout 373,689 B、stderr 626 B 已按同一不可变版本逐块收齐；391 条 Cargo JSON 只有一个成功的主程序产物和一个成功 build-finished。全部原源码、registry 与 115 个旧/新保留对象前后逐字身份一致。

Cargo wait4 CPU 158.468603 s，wall 120.21180711500347 s；整个 cgroup CPU 169.889592 s，memory.peak 3,882,323,968 B；driver CPU 11.288661251999999 s，wall 137.1126955221407 s。不同时间/内存口径分别保留，不把 driver 或单个进程峰值当总成本。

这闭合构建，不闭合 MCP 传输资格。下一步独立冻结同一已完成事务的正常 stdio 调和：原 owner/state/请求/完整恢复模型不变，最多两工具请求，原生编辑预算 0。当前已安装 live HIA profile 仍仅整数/布尔；本研究二进制不代表 installed provider 支持 F64，也未改生产指针。
