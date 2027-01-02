# 生产标量输出接口 CI V3 原始结果

状态：FAILED_OR_INCOMPLETE。原run 53277051667 / job164990857742 / attempt1，source13c77e9bbc2993a5c37137abff0471223dd67740，launch8278165055dfee47003b43be2b1b55b335ca1a82。

正常命令 just test --locked -p codex-hepta-agentd -p codex-hepta-infer-worker-host 执行1054项，1031通过，23失败，runner跳过35项。nextest原重试23项仍失败。TEST返回100；FIX、FMT均未进入；没有重放或缩小测试范围。

新标量导出的四项回归实际通过：完整四状态与原始记录、缺失/重复episode拒绝、实际签署的不同单位拒绝混算、撤回后的旧freeze失效及新导出保留未知状态。它们不使整个CI变成通过。

失败信息分组：12项environment variable not found；10项找不到真实codex二进制；1项capture host因同一codex二进制缺失无法启动。还需要沿原fixture确认12项的变量来源，之后用真实构建依赖修复，不能设置假路径或过滤失败。

完整原ZIP250件9178994B，SHA256 5653124c9d86668bc6296cbf3ab2e787fdb7cd061ae8a86b12af93507eb3010e。完整原RESULT411166B，SHA256 66f2eb66eb0a2d42f879152423ddaec4e33f15c4ea4902dda8fba0559a65f6c0。归档和完整job日志已持久保存Library。

只读核验执行920检查：249个非RESULT原件与登记的完整长度/hash/关闭/fsync一致；49个命令原返回与完整stdout/stderr一致；BASE/STAGED/BEFORE_TEST/FAILURE_AFTER四快照、26构建输入及10目标来源吻合；17个控制来源前后相同；无额外源修改。JUnit保留全部失败与原重试。该只读核验没有运行Rust、求解器、格式化或模型。

后继AuthBus结算只读接口是另一组六个生产后像，本run不覆盖它。原失败记录永久保留。
