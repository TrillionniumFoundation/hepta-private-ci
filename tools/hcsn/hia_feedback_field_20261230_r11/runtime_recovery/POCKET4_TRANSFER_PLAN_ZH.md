# Pocket4 输入迁移：资格尚未启动

原 ROG nextest upload 已正常 commit 且独立 file_info 全文件读回：11,729,134 B，SHA-256 38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311。沿用原 ID，没有更换请求重传。原工具下载 UNKNOWN 与原 HIA registration UNKNOWN 仍独立保留。

ROG 当前观测 available=5,097,779,200 B，未满足资格的 6 GiB 初始磁盘门；不降低该门。根代理已观察 pocket4 的878,273,884,160 B可用空间、约7.33GB available memory、Linux/Python3.14.4及24逻辑CPU。该观察不是编译或测试结果。

唯一资格代码继续固定250f66a中的qualify_observer.py，SHA e2830d13f46628c9afb52d4665767a1aef0097b8718efaac7aeb5f8ab1c5788a；launcher字节也不改变。BASE按Path.home构造，可在新账户下保持相对目录布局，无神经/数学或Rust源变化。4GiB总cgroup内存、1CPU、1800秒含归档、1860秒外限、6GiB磁盘、两种feature配置与18×2固定函数全部保持。ROG与pocket4资格实际启动数目前均为0。

## 准备步骤与边界

1. pocket4_toolchain_probe.py 仅查询已安装Rust1.95.0、cargo版本和cargo/rustc/rust-std/clippy/rustfmt组件，不安装工具链、不编译、不运行夹具。独占输出目录保留各个版本命令的stdout/stderr与报告。计划外限70秒、单命令10秒、512MiB/1CPU。需要Linux x86_64及原6GiB门。

2. bundle_observer_source.py 在ROG对原RAW6收据固定SHA、精确922普通文件集合与每个字节身份核验后，打包已格式化源码。打包前后再次核对原字节，保留失败。计划主限60秒、外限70秒、512MiB/1CPU、压缩归档上限32MiB。源码不得改变；只新增自有归档和报告，0编译/夹具/科学。规范化tar元数据为固定mtime、匿名uid/gid，文件权限按Git执行位恢复。

3. 完整源码包仅含公开固定Git代码与身份清单，不包含原运行器私有日志或账户路径。归档身份先固定并回读；需要时通过Git blob传输，pocket4恢复器仅接受固定压缩SHA、精确成员集合/大小/逐成员SHA，拒绝链接、路径逃逸和额外成员。恢复器需单独冻结，尚未在这里假称已实现。

4. 原RAW6_PREPARATION.json完整328,445字节通过已经授权的H文件接口直接传给pocket4，保持原SHA eaf45dd8…；不将它重写成新宿主成功准备，不把含原账户路径的运行器收据混入公开源码包。固定nextest归档可从同一官方地址获得并核完整SHA；若直接传输，须另记传输身份与成本。

5. 新provider及输入准备结果、恢复器和实际资源门供根审阅后，才为唯一pocket4功能资格固定启动身份。未知只恢复该原身份。没有因迁移重放任何旧科学/HIA/UNKNOWN请求，没有部署服务或修改已安装runtime。

本次provider变化不等于同一运行身份。后续结果必须明确pocket4、实际Python/Rust/文件系统/资源与新的唯一执行身份；既有ROG准备和失败成本不能从总账中删除。
