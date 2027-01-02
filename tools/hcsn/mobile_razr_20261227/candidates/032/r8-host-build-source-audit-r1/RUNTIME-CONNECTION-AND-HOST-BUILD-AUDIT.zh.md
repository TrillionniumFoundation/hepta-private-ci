# razr 连接与新 HOST 构建源码审计

## 结论

两类新独立 HOST 构建可以与原 UNKNOWN 作业分开。新的构建必须有新请求身份、新独占输出目录及实际输入／输出记录；不重用原作业目录，不把旧作业改记成功，不部署或执行手机产物。此结论来自完整源码读取和本地 AST／字节比对，未运行 HOST 构建或手机工具。

审阅版本：hepta-runtime 837d0b1b78c1230b6953dcc6a35a738799961df7；hepta-private-ci 68a8dec4c4c85439526cc9c0db959fda7307975e。

## 原连接错误及现在的区别

runtime 的 src/mcp/runtime/ssh_direct.rs 使用进程级 OnceLock<Proxy>；shared() 在旧 core.stop 已取消时返回“direct SSH owner stopped; no automatic replacement”。旧 proxy 保留原子进程 custody，没有同进程自动替换入口。最终错误不能确定最初停止原因；本审计没有修改其停止或权限语义。

root 随后观察到远端 typed 读取恢复：4048 的状态请求已进入远端 Python，并在 private_job_directory 打开原 job ID 最后一层时 FileNotFound。jobs.rs 的 status_job 先读取原 controller JobRecord，验证 ssh_target、execution mode 和 configured state_dir/jobs/id，再由 create=False 的目录读取校验原目录。该结果说明原 controller 记录与配置文本绑定已经通过，远端观察中缺少原任务目录；不能据此证明原作业从未执行。相同 alias 字符串也不证明同一物理主机、boot 或文件系统。

health.rs 中 authenticated 与 reachable 都等于 status==Healthy；ssh_failed 时两个 false 不是精确认证失败诊断。ControlSocket 已存在而关闭 multiplexing 的提示本身也不解释原 job 目录缺失。

源码：
- https://github.com/TrillionniumFoundation/hepta-runtime/blob/837d0b1b78c1230b6953dcc6a35a738799961df7/src/mcp/runtime/ssh_direct.rs
- https://github.com/TrillionniumFoundation/hepta-runtime/blob/837d0b1b78c1230b6953dcc6a35a738799961df7/src/mcp/runtime/jobs.rs
- https://github.com/TrillionniumFoundation/hepta-runtime/blob/837d0b1b78c1230b6953dcc6a35a738799961df7/src/mcp/runtime/health.rs

## Getter 构建闭包

build_getter.py 只有四个实际子进程：生产源 javac、测试源 javac、HOST Fake Source 合同测试、D8。完整测试源只构造 Fake 并执行 Vd1059Contract.run，不构造 AndroidSource，不调用生产 main、Binder、ADB 或手机。D8 仅生成产物。

四个冻结文件按原目录暂存，原 builder 字节没有变化，摘要在 GETTER-SOURCE-MANIFEST.json。显式产物全部进入 root/build-r1，build-r1 必须不存在。新 HOST source root 由 root 指定为 /home/qq/hepta-razr-d1b5e200-r8-vd1059-getter-r1。

现场必须绑定 JDK java/javac（及该 JDK 运行内容）、D8 JAR、Android JAR 的真实路径和摘要。Android JAR 原摘要为 d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a。source/*.java 必须恰为两个冻结生产源。原脚本未限制全部 JVM／编译器内部临时文件；需要的临时目录由构建环境管理。

原4059继续保持 UNKNOWN。新产物只形成新的构建资格，不表示有效 WM mode 已观察，更不表示手机资源已释放。

## Native 构建闭包

原 builder 20037 B，SHA256 008d13e2fcb632a986a9766189f94b43a9e1ba9a3ac1f4aae04b32b4fc9763e0。本地 AST 提取的内嵌C与发布 calculator032_owner.c 完全相同：12137 B，SHA256 2ef87ea9e374d74521f94976a13257ebede6bf90167e1cd6ac30c211dcbbdf23。

root 取回的两个间接执行输入已完整读取并再次核验：
- compile.command.json：1067 B，SHA256 482c579b63a68d583a78e2a5d79224836d57e98af3491038a7149b465758f400。
- observe_calculator032_r3.py：16482 B，SHA256 55a8c4f78d00f1042c22eff182db41a0d9695a6bf2315fb0d47d2c58fcbe9634。

历史 observer 以 historical_proc_contract_only 模块名 exec，顶层只导入标准库、建立常量及定义函数；main guard 不成立。builder 实际仅调用 parse_proc，其调用链为内存解析、格式校验和摘要计算；没有调用 prepare、run、Phone 或 observer 的 main。

原编译 argv 使用 NDK r26c 的 clang-17、--target=aarch64-linux-android31 和对应 sysroot，后续只有 C11/O2/警告、PIE、stack protector、RELRO/NOW、输入C与-o输出选项。没有插件、ADB、手机命令或运行生成ELF。builder执行一条编译命令后只读取 ELF 并检查 ELF64/AArch64/ET_DYN/linker64 字符串。

所有显式文件写入原 builder 的 root 和 root/tmp。新构建应把该 HOST 输出 root 以新源码身份改为新独占目录；若输入需从已保存原件恢复到新路径，应保持全部原内容摘要并在新源码差异中记录路径映射。原手机 task、boot、pid/argv、journal和固定手机执行路径常量不因重建而改变。

编译输入清单保存在 NATIVE-BUILD-INPUTS.json。除主clang外，现场还需记录同一NDK的实际sysroot、resource目录、linker和运行依赖；不能把主可执行文件摘要当成整个工具链摘要。原405f继续UNKNOWN，新编译不能授权运行ELF或修改原phone journal。

## 保留原身份

- 1a2d49df07a-5600-4048：原033 retained owned/null审计。
- 1a2d49f97be-5600-4059：原getter构建。
- 1a2d4a162ba-5600-405f：原native构建。
- 原只读PTY身份由root接续文件保持。

本审计没有取消、重派或补造这些原作业。所有新实际 HOST 执行、手机操作及 branch ref 修改仍由 root 负责。
