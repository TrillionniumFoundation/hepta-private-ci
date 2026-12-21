# V5 no-run 构建实际通过

唯一 desktop 作业 `1a29782fced-d253-2c5b` 已 succeeded / exit 0。冻结请求只执行了一次 Cargo lib-test no-run 构建；测试、HIA 补丁、模型和价值递推执行均为 0。

完整 Cargo stdout 381,201 B（399 条 JSON），stderr 738 B。唯一主 crate 测试 artifact 和最终 build-finished=true 已逐条核对；仅保留原 `weight_saved_head_exact::Screen::receipt` 未使用警告。新生产 consumer 的方向性代码与 22 个测试用例均已编译，但 22 项尚未运行。

实际保留 ELF 为 214,954,256 B，SHA `ded84345c6a67b979cf9ac4ea3e0aea6c06c3b3d047228d3e86f664038362955`，0700、uid 1000、单链接；正常 h_file_info 读取与构建报告全 SHA 一致。其位置是独立研究目录中的 `build_v1/qualified-lib-tests`。本小证据包保存完整来源、日志、manifest 与该真实二进制身份，未声称已把 214 MB ELF 传入 Library。

723 源文件 18,502,323 B，production implementation `9573c412241ad341b166d24a754659de182bcd1bbcbedba56a6bd9a10309e27a`。完整基础源、新源、83 件保留原件、360 crate 归档和 8 个主机输入的前后核验一致。完整材料复制前缀与 Cargo started 原件已取回；首次只读 CARGO_STARTED 请求曾遇 SSH 会话拒绝，该错误与随后同文件读取均保留，没有重启构建。

实际 Cargo wait4 CPU 214.357678 秒、wall 166.48285145964473 秒、maxrss 5,242,024 KiB。完整 cgroup CPU 224.541656 秒，内存峰值 5,653,475,328 B，driver wall 178.5035329530947 秒。原 V4 失败构建 77.919016 秒 cgroup CPU 继续单列；原 V3 成功构建 509.864917 秒也保留，三个构建累计 812.325589 秒 cgroup CPU。后续五补丁仍是独立请求，原 V2 两次实际调用不被覆盖。

本结果闭合编译门。已知严格负值、UNKNOWN 与未完成 inverse 的五次补丁验收尚待独立根审；研究二进制成功不代表当前 live MCP F64 profile 或生产安装已通过。
