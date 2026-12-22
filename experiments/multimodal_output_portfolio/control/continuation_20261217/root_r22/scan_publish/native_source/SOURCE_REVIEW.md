# SCAN-PUBLISH-01：一次有界原生验收载体（待 ROOT 派发）

## 固定范围

源码固定为 22e9f7df460818ba9aaeadd0e08961ca1e81abda / tree 092e11e2f82905aa9703c3b098e97b69be7d5b0f。原始六个 writer、真实 reader、六个候选后像及一个测试模块全部全文绑定。六个 save 站点来自三个 body 及其三个生成入口，是一个同构发布缺陷；不将其统计为六个独立缺陷。

源修复交付 9a4eabb6ef3aee6bc99c1cd8f95b1d9abbbbd175 和七文件精确补丁 585916511c6fef1b93392f7ca6c1efa2ed9c5aff 保持不变。载体只在新建私有目录中制作 old/after 两组源码。研究仓库已有历史脚本、PROTOCOL、EXECUTION、RESULTS 和封存哈希均不改；不执行训练主入口，也不把历史训练超时归因于本竞态。

## 行为反例与接受条件

真实旧 save 先以 xb 创建最终名字，再调用 json_bytes。测试只在这个实际编码调用处插入有界 Event 屏障，最终委托给原 encoder；save 函数本体无改写。真实 reader 使用源文件 main 中四个原样 AST 语句：等待 is_file、读取完整文件、解析 JSON/selected。只执行三段实际 writer 定义和这四个 reader 语句，其余训练入口完全不导入、不执行。

旧正常组为两个方法 × 六来源 = 12 个通过 subtest：完整串行往返、既有目标不能覆盖。旧反例组为一个方法 × 六来源 = 6 个失败 subtest，必须全部是指定 AssertionError；完整事件及 observation 必须同时证明最终文件已经存在、长度为零、空内容 SHA-256、真实 reader 抛 JSONDecodeError、未进入等待循环、两线程已 join。编译、导入、线程、文件系统、资源或超时错误均不能计作反例。

修复组为三个方法 × 六来源 = 18 个通过 subtest，零 skip、零 expected failure、零 error。并发 observation 必须证明屏障期间最终名字不存在、reader 实际等待、放行后 reader 成功、两线程已 join。常规往返与既有目标不可覆盖也全部复验。报告将方法数与来源 subtest 数分别列出。

候选先向同目录 .publishing 文件写入并 flush/fsync，再用 os.link 原子发布最终名字，最后删除临时名字。没有覆盖既有目标；不支持硬链接的文件系统直接失败。异常留下的临时文件保留供诊断，不隐蔽重试。结论限定为实际 Linux 文件系统上的名字发布完整性，不声称跨平台或掉电后的目录持久性。

## 有界载体与证据

固定 ROOT 为 /home/qian-qi/HeptaRuntimeTasks/ndu-r22-scan-publish-native-v1，已存在即拒绝。外层 H 为 CPU 100%、512 MiB、nice 15、100 秒；工作总时限 80 秒，证据发布截止 95 秒；单子命令最多 30 秒，子进程 CPU soft/hard 60/61 秒、文件 16 MiB、FD 256。此总时窗比所继承 CE01 v3 载体收紧；没有增加资源上限。

子进程 spooled capture、Linux WNOWAIT 保留 leader 所有权、默认 SIGCHLD 和唯一 waiter 前提、killpg 后 wait、真实退出码与超时/输出截断区别均逐字复用原载体。父进程成功读取有 cap+1 内存界；轮询之间磁盘日志仍可能短暂超过 1 MiB，最多受继承的 16 MiB 单文件硬限约束，未宣称文件系统总配额或强沙箱。

没有 Rust、NumPy、PyTorch、模型数据集或安装步骤。已有 Python/Git/just/uv 的完整文件身份与 --version 保留；实际 worker 还拒绝 torch/numpy/transformers 模块被导入。只有 Python 语法 compile、实际 unittest、私有 Git baseline 与既有 just fmt 工作流。

INPUT 全文 882845 字节，小于 1 MiB 原上限；REQUEST 内嵌精确 stdin 字符串和完整 carrier，稳定 key 绑定二者 SHA-256。ROOT 应按封存 request 原样使用，不改来源或现场选取其他测试。测试/reader/source view 每组 8 路径，所有固定支持文件、全部原件/后像、每阶段 manifest、观察、测试报告、每个实际 fixture 和所有完整 stdout/stderr 均进入最终清单。失败也保留执行到的真实前缀。

## 格式化边界

测试后确实调用固定仓库 codex-rs 目录下的 just fmt。原 scripts/format.py 的默认 Python scope 仅 sdk/python、scripts 和 .github；本批七个变化都在 research/，故预期选中零 formatter。载体要求实际 stdout 精确为原无变化提示，并明确记录这个空选择；不能称为研究 Python 已格式化。所有测试过的 16 个 old/after source view 与七个变化路径必须逐字保持；fmt 后不重测。

## 已完成与未完成

116 项纯 JavaScript 静态身份、参数、闭包/输入/请求/继承边界检查通过；从 CE01 v3 到本载体的两文件派生补丁 141+/151- 已精确重放。源修复原 46 项与七路径补丁没有变动。这些不是 Python compile 或原生行为成功。当前没有 H 调用、Git ref 修改、原生执行或模型运行；一次 ROOT 独占派发仍须独立源码审阅与全部真实日志验收。
