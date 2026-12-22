# CE01 native carrier v4：编译器专属、实际可确认的 jemalloc 配置

v3 原始失败保持：job 1a29c48897a-d253-80e2，RESULT ad173efb93fb08600ae08ab1f73c7cd1c68bd646，MANIFEST 4d5bc908e202b7bedf796507631442b5b320928e，第四次 compile_after_direct 的完整 stderr 为6cf876fe870f155b32b6ae4abec6b1fa07ce3d54。实际诊断为 rustc-LLVM ERROR: out of memory / Allocation failed，退出-6；前三次 compile/list 已成功，CE old4、old6、after10 和 fmt 均未运行。没有观察到每个编译进程的 VmPeak，也不声称已证实具体内存限额或 OOM killer。

本次仅按独立诊断7d1bd11e54e0817e217d69f69c25b7ff60795db5调整编译器进程环境。精确版本链是 Rust1.96.0→tikv-jemalloc-sys0.6.1→jemalloc e13ca993e8ccb9ba9847cc330696e02839f328f7。该 Linux 编译器分配器读取 MALLOC_CONF；本代理独立读取固定 jemalloc.c 的 obtain_malloc_conf/malloc_conf_init_helper 两次扫描、五个来源及成功 Set conf value 的真实打印代码。glibc 的 MALLOC_ARENA_MAX 与未证有效的 embed-bitcode 调整均不采用。

## 唯一变化

新私有根 /home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v3；这是载体版本v4的新根，不是重放v3任务。仅既有 rustc --version 和原四次 rustc 编译使用复制环境，设置：
MALLOC_CONF=abort_conf:true,confirm_conf:true,narenas:1,retain:false
并从该复制环境移除 _RJEM_MALLOC_CONF。父进程全局、Rust测试二进制、Python worker、formatter环境保持原样。编译器子进程继承上述配置。

全部原19基线文件、5支持文件、8产品/测试payload、17模块的direct闭包、原Rust flags（含codegen-units=1与lld --threads=1）、原old4/old6/after10语义与四个精确JSON整数、私有Git/fmt流程均不变。CPU1、512MiB、nice15、180秒work/200秒publication/210秒H、每子命令30秒、CPU60/61、FSIZE16MiB、FD256和原WNOWAIT/默认SIGCHLD独占回收不变。

## 严格确认与独立解析器门

唯一最终 parser 是0a5fc28b1db8a9a2e6c138f3f0912f0710747dc1（parser v3），35完整fixtures为c74d1dee2189ed04891674e6187d4e0cc3263f49，peer DEL2c15e5192d92da87e914e171757270d78e829202。早期parser两个版本未执行；v3保留线性扫描并明确区分独立closing quote，避免只有opening quote的source5被当作空串。完整helper逐字inline，并在实际进程中自校验唯一出现、写出其原件。

实际载体解释器先执行全部35fixture：4正例核对完整返回字典，31负例只能由ValueError拒绝；其他异常、缺项或错误接受即终止。它们单列 ALLOCATOR_PARSER_FIXTURES.RESULT.json，CE_methods_counted恒为0，不能冒充CE10测试。

随后必须对 rustc --version 及每次编译的完整stderr验证每个startup块：五源顺序和标签；source4全字符串精确一致；四条成功set按顺序完整；source5显式为空；最终四选项一致；所有多块逐块合格。缺块、半块、截断、块内非allocator输出、未知allocator诊断、块外set和后置覆盖均拒绝。每项确认绑定原stderr的bytes/SHA/Git identity，并且还必须满足真实进程returncode==0。全部五次配置确认另有数量/标签顺序门。完整spool原日志保留；原磁盘短暂overshoot与cap+1内存读取边界没有改变。

## 已完成的检查与尚未完成的工作

已有233项包/源闭包/计划静态检查、60项新delta检查、86项独立JS解析语法检查。新载体去掉声明的新增段、恢复root/编译环境调用后，完整字节精确重现v3；新INPUT移除三项新元数据并恢复root/worker/carrier pin后，原始字节精确重现v3，包括±2^55的十进制整数token。REQUEST.stdin就是完整原始INPUT字符串，没有parse/stringify重新生成其数字。两文件统一diff已精确重放。

这些是源码与字节核验。本代理未执行Python编译、35个原生fixture、rustc、CE方法、fmt或H，也未改refs。编译器确认只是实际初始化配置证据，不能保证降低VmPeak或足够容纳该crate；任何编译失败仍不构成CE反例。ROOT须在独立peer复核后唯一调度本请求，保留失败原件，不无变化重放。

v4不会纳入新发现的第五处CE05或SCAN-PUBLISH修复；这两批有各自独立后像和待验收边界。原四站点产品语义保持冻结。
