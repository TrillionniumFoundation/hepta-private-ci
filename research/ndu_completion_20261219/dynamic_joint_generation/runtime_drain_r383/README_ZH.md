# Exec drain V2：前缀保存与 reader owner 取消

这是唯一供后续采用的 V2 SOURCE_ONLY 完整包。固定父本仍 c7310da2c6aa027914352067b9e79a2715bfa014（tree e7aad8fbb3f8ce78ef02508eca94650f97255139）。V1 27d3bda96472b4143b23fa6c9cf8f0e85d452fac 原样保留；它从未获运行资格，不覆盖本轮新 scope。

原父→V2只有 core/src/exec.rs 与 exec_tests.rs 两文件，总300新增/26删除=326行。V1→V2仅125新增，其中生产恰三行：一个注释、两个有名称的 token.clone().drop_guard()。其余122行是分开的实际生命周期 fixture/helper。无新的生产 helper、无 test-only生产hook、无依赖/feature/lock/权限/截止时间改动。

## 当前结果

V1已经把成功读取的chunk先写入原cap缓冲，再尝试live事件；原逐stream I/O timeout到期以token取消替代task.abort，合作reader返回已存前缀。V2补齐reader所有者消失的路径：两个guard在任何reader spawn前就建立，整个consume_output作用域持有；stdout读/Join首错的?、child.wait/kill早错或整个Future被丢弃都会cancel两个token。

原primary error对象与返回类型未改；没有为收第二错误而重排错误优先级，也未宣称两错误都会被API返回。guard析构只是请求取消，不能同步await join；合作reader仍需运行时继续调度，阻塞poll_read/停摆runtime不在硬实时承诺内。整个Future被丢弃时没有结果接收者，V2不声称把输出重新交还已取消caller。真实I/O错误路径自身的已读buf丢弃仍是原返回合同，不夸称所有错误前缀均保存。

## 新两项回归源码

- consume_output_drop_cancels_both_pipe_read_waiters（Unix）：真实Child与两条OS匿名管道，外部writer活着且管道为空；实际consume_output已被poll并启动reader，丢弃整个Future后事件receiver须关闭。观察结束前不关闭writer，排除EOF造成假通过。
- consume_output_drop_cancels_both_full_queue_send_waiters（Linux）：两条真实pipe预填短前缀，live channel容量1已被原事件占满；只读FIONREAD确认两个pipe均被真正读空，current-thread上reader已让出到满队列send。然后丢弃实际Future，在释放队列槽前两token已cancel；原队列对象保持不变，不准补发两个pending delta，receiver最终关闭。

这两项分别覆盖read等待与send等待；若缺任一guard，前者仍有sender挂起，后者会补发delta或不关闭。已有V1真实ShellTool/FullBuffer前缀测试与direct reader慢消费者测试逐字保留。全是待运行源码，没有生成before FAIL/after PASS。

## 资格与交付

锁定tokio-util0.7.20的CancellationToken官方API已读，drop_guard作用明确；Tokio1.53.3的ChildStdout/ChildStderr::from_std官方API已读。std当前文档显示pipe稳定于1.87、OwnedFd转换早于项目1.96；本轮精确1.96文档访问失败保留，不冒充已读该版std或编译成功。Linux FIONREAD为非标准观察接口，fixture明确只在Linux构建。生产guard适用于原平台，不等同所有平台已测。

正常顺序仍 just test -p codex-core → just test → just fix -p codex-core → just fmt；不在fix/fmt后复测，Root独占执行/ref。完整before、V1 after、V2 after、两层diff、AGENTS、正常合同、support caller和pin全部随包。0 Rust/H/科学/AST/普通ref。
