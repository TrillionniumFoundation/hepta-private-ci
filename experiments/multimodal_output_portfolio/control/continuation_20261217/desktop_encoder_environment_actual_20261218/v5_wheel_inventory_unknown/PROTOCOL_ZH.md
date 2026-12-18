# V5 owned wheel 原字节诊断

仅 ROOT 可正常启动；作者只准备源码，没有执行候选或下载。源仅 stdlib，未导入模型/新包。
输入固定为真实 failed V5 task 的 tmp、wheelhouse 两目录，以及其原receipt和wheel_lock；两小原件全SHA固定为 d1b0ffe3... 与 c772eb3e...。
无源目录写入/网络/安装/清理/重试。正常H日志是唯一输出；没有读取旧环境缓存或其他任务。
全路径canonical/nonsymlink、目录深度≤6、每层≤512条、最终≤512个记录；非普通文件和symlink记录为未读取。只对固定24个wheel文件名读body，其他条目仅stat。
候选单文件≤128MiB、累计hash输入≤256MiB；每文件同一O_NOFOLLOW FD完整SHA/size、前后stat，完整候选再在同FD核唯一顶层METADATA全原SHA和完整依赖字段。
不足长度、SHA错的partial会保留其实际size/SHA/status，不当作完整；多个同名候选分别记录，不擅自选用或覆盖。
未读body的条目不宣称fullSHA；受限失败只保已完成prefix，不冒称全目录完成。大整数stat以十进制字符串保存避免JS精度损失。
源码45秒是逐操作/读chunk的检查点，真实H外层60秒/256MiB/CPU100%/nice5；无子进程。stdout上限262144B，路径记录累计≤196608B。
H-view wheelhouse原空可见列表与tmp SSH255原错误均保留。SSH错误不是目录缺失证据，本诊断不改路由或权限。
实际结果只能给下一独立V6申请显式候选路径；V6仍须复制时重核同size/SHA/stat及内部METADATA，再正常离线安装，不凭Download日志或本诊断名称直接准入。
