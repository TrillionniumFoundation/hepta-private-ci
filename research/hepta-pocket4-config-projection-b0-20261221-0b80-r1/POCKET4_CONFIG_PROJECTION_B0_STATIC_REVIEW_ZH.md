# Pocket4 配置正文 B0 独立静审

审阅范围为本地源文件、协议、输入绑定和 1264 字节 FD 修订；没有导入/执行探针，没有访问 Pocket4、配置正文、provider、模型、夹具或其他运行态。

原完整源码 23565B / `cc956a0d72f650f8478ca941fcee6d3cc60025bcc2dfd25189ed53b318726bbf` 已读；最终源码 23663B / `88a4c2cdbb36b0521c9c7c36849c2eb19a9766aed895dadf8036757f044e2d96` 的唯一修订在成功 open 后先计数、纳入 held，再读取 fstat/metadata。finally 仅取 held 中 fd 关闭，因此本次指出的 fstat/metadata 异常漏关和漏计问题已收口。差分 SHA `b6f279220ccc2535b30259bebe7e61496e7468c23bad793c15f7594a8fd5858e`；最终 DRAFT 协议 SHA `8ec735f2ef405f2e68b0b8cce176b76847dc7bce1a0af5ab105d524f87233534`。

未发现新的执行前阻断，具体边界如下：

- 固定原八引用和唯一已解析 fragment target；九 endpoint、八正文；已知七文件 2133B，目标最多16384B，每次 read 请求先核总18525B与32调用帽。NOATIME失败拒绝，无fallback。
- Linux x86_64 LP64 的 syscall267、空路径、原 O_PATH fd，以及4097B满长拒绝、完整目标字节SHA/字符串相等门，保持已审 ABI。没有 libc readlinkat fallback，也没有打开未知目标。
- 先捕获全部正文与同fd身份，再输出整文件长度/摘要；不外传正文或单个敏感值及其hash。随后只给固定白名单枚举、计数、词法布尔及明确允许的 replay cap 整数。未知键、账户、client/agent、目录、instrument、命令参数和credential值均不输出。
- 每个文件按受限literal语法独立解析；不推导跨文件优先级、manager实际加载状态、历史退出进程环境或具体INVALID分支。一个文件不支持只保脱敏失败，余下已在内存的固定文件可继续投影，整体仍FAILED。
- 3CPU/5秒alarm与guard/8秒H、128MiB AS、1核、nice15、无子进程；stdout64KiB写前累计门。TERMINAL flush之后再次核CPU/wall，最终通过还须原H durable exit0及完整未截断日志。协议诚实保留实际cgroup未核实、多文件非原子快照等限制。

这份静审只确认当前有限读取与投影合同，不能替代正式唯一事件的实际字节身份、终态和资源验收。
