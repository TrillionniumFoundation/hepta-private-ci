# 输入恢复与 nextest 版本门的实际资源入口

这些入口只处理固定输入与版本兼容性，编译、夹具、资格和部署次数仍为 0。原 qualifier、launcher、测试集合和资格预算均不改。

launch_input_restore.py 先核恢复源码 0e057496… 的完整字节，再从当前统一 cgroup 读 memory.max 与 cpu.max、从内核读 affinity；必须分别为 512 MiB、quota=period 的 1 CPU、[1]。实际读回与源码前后 SHA、返回码和完整耗时保存到独立外层收据。启动信号计时器 60 s，外层 H 使用 70 s；执行的是已独立审阅的原恢复器字节。source 的目录及原件门没有变化。

probe_nextest_version.py 仅解开固定 SHA 的官方 nextest 归档，选择唯一且不超过 64 MiB 的 cargo-nextest 普通文件，逐字保存并记录二进制 SHA。在独立新目录内以 exec 替换同一受监督进程，argv 只有 --version；没有 Popen 子树、安装、编译或测试。输入准备和 exec 共用从开始计算的 15 s 闹钟，H 外层全程 20 s，512 MiB/1 CPU/[1] 的实际 cgroup 门相同；初始 6 GiB 磁盘门保持。输入收据只称 input_verified，version_passed=null；必须另外检查 H 正式终态、实际 stdout cargo-nextest 0.9.137 以及二进制读回，才称运行版本门通过。

源码压缩包是原 ROG 打包的 3,964,926 字节，61 个固定版本分块完整收集。两次只读分页遭 SSH session refusal，使用同一路径/版本恢复成功，没有重跑打包。重新组装后 Git 独立返回的 blob c79b051cb6a5b39da2c762350a211b8a0b362ea8 与原 ROG 包身份一致；完整原压缩包随此提交保存。其内容只有冻结的公开源码和成员身份，无私有 RAW6 原日志。

所有新资源入口都须使用各自唯一准备 identity。它们不取代仍 UNKNOWN 的 HIA 登记、早先依赖准备或旧 Colab 请求，也不把这些旧身份改成 0 启动。此提交没有运行准备入口或资格。
