# Runtime actor/session 剩余源码审计

固定基线 85f378d4738b655294ff3b31647a2817ba87232c 的 code-mode-runtime 剩余七份源码已逐字全文审读，共65,608字节。新增覆盖仅这七条，canonical累计1526/3898，尚余2372；没有把抓取文件、读测试断言或此前已读文件重复计数。全仓与最新 main 全量审计仍未完成。

actor 对 yield、pending frontier、终止、completion/store提交、丢弃观察者后的输出恢复有明确状态分支。现有测试覆盖这些竞争；本次没有运行测试，因此没有新增 PASS。callback drain 的终止界依赖 host 遵守 cancellation token，源码未给任意 callback 的强制 deadline。

独立 timer 窄审全文核验了四份候选源的取消/到期竞争与析构次序：先断 cancel sender 再 join；已入队事件不被撤回，但移除回调后旧 ID 无回调可执行。现有三项纯 std probe 的 rustc1.100 实际通过，不替代项目 rustc1.96/V8正常测试。候选仍为 SOURCE_ONLY，原生产文件未替换。
