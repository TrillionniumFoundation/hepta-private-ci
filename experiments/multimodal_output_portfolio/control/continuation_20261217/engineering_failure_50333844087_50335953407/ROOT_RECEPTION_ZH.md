# ROOT：两次失败工程门的完整原件验收

ROOT 在独立输出目录运行已全文审阅的纯 stdlib 收件程序 e698f5a4078907af12894f7f9448c65f351ca4b2，实际 exit 0，工具记录 wall 0.132225375 秒。
两份完整 ZIP 的 CRC、逐成员 bytes/SHA256/Git、manifest、命令原 stdout/stderr、source original/before/final 和 JUnit 均完成接收。
ROOT 两份报告原字分别与 d3bec67249e76bf0067f044daa063909cd120a3e、d6d7460be27a83d312bb9f0bf677c0da5a270e1a 相同。

Owner 315 个完成记录中 288 pass / 27 fail；另 74 个因信号尚未完成，原 profile 6 skipped。Cache 201 个完成记录中 200 pass / 1 fail；另 35 个未执行，原 profile 1 skipped。
两次冷编译实际成功；1200 秒测试命令包含编译，最终 exit 143、组已消失。fix/fmt 均未开始。
Owner 23 个 SUN_LEN、3 个缺失 codex，另 1 个 wiremock 零请求保留未单独归因。Cache 的实际失败是缺失 codex。
六个必要 cache 测试和 owner 原 native fixture 确实通过，但它们不能替代完整 gate。

新 private terminal V2 工程入口已独立发布于 b8ed08e6391c7ab893523d3fba9639a4af8be088；实际 run 50367523849 在最近一次查询为 queued。
它采用短私有 /tmp、同冻结源码构建真实 codex CLI、分开的冷编译预算和更大的有限 test 预算；本目录不宣称新门通过。
旧 private run 50354880829 未被成功取消。完整失败原件不被改写或删除，未为接收再次运行 CI 或任何科学计算。

ROOT_EXECUTION.json 是真实纯数据接收工具回执；DELIVERY.json 列出 18 件原件/报告/历史。数学、模型、encoder、训练和部署验收仍须各自取得实际证据。
