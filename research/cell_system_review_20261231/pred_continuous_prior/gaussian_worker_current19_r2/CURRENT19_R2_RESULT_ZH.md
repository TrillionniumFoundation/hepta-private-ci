# Gaussian 纯计算 worker：固定 current3c3 的 19 项资格

## 已完成结果

固定基线 `3c3ad76133539a319d9687719cbee6719d52f203` 加本轮最终 14 文件增量，实际外层退出 0。原双包 `just fix`、`just fmt`、`just fmt --check`、`just clippy`、标准 final-bin 构建及限定 nextest 全部退出 0。19 项指定测试全部通过，失败 0、指定项跳过 0、重试 0；另有 819 项不在本次执行选择中，不能算通过。

受测末态 capsule 为 129469 字节，SHA256 `688e3364c49fdbabd64edade3dea2e932753c08333ee34c973ed535343add292`，Git blob `8a3a1f96b290f8fd6e0163ec091b0632eb80384d`。相对冻结前候选 `f2765dbd…`，原 fix/fmt 只改变两个测试相关文件的换行，另 12 文件逐字不变；完整差异 1906 字节，SHA256 `c192ec344717b15e2f992c920ae8cb6f0295061e0bbe110b845ace7523186798`，Git blob `2612889e6da4bea2129a278d944ebd9c4d2b59b4`。

## 这次实际补上的边界

新增生命周期测试实际 poll 公共 `execute` future，等到原 Child 已创建的确定性事件，再在写 stdin 前丢弃携带 DropGuard 的 future。随后从原 worker 取回一次保留的完成事实，核原 PID、完整 request digest、取消错误、SIGKILL 和已回收状态；再次读取无重复完成。原父取消 token 未被取消。握手使用通知而非依靠 sleep 猜测时序。

完整 stderr 有 6 条带标签记录，包含 8 个原子进程观察：3 次正常返回完整帧，1 次数值拒绝，1 次定点 calloc 返回 NULL 导致的 SIGILL，以及取消、绝对到期、公共 future 丢弃三次 SIGKILL 清理。8 个原 Child 均已回收。这个表是进程观察计数，不能当作所有原生模块调用的计数。

分配故障用例在原实际分配位置注入 NULL，保留原 SIGILL 事实和零输出，再通过一个显式新调用验证后续正常计算。它没有把失败自动重试成成功，也不声称已证明自然系统 OOM、业务 checkpoint 恢复或原参数采用。取消/到期测试中已派发清理仍是原底层 collect 路径；公共 future 的端到端测试仅覆盖上述 spawn 后、stdin 前的明确边界，未覆盖进入 native 后才丢弃。

## 构建与完整工程身份

标准 worker 由原 Rust 1.96.0 的 final-bin `cargo rustc … -- -C strip=debuginfo` 生成，479302376 字节，小于产品 512 MiB 上限，SHA256 `2bdfa83250a767d89f81ea3aba5d8bf2ba1a066d907c28cb5b527a6ea84551f8`。本轮手工 ELF 改写 0、链接后 strip 0。原保留的失败 ELF 和旧产品字节未改写，也没有把新产品与旧产物声称为同一二进制。

Clippy 的范围是原仓库双包规则及新增模块已有的词法 deny，并非此前失败的额外全依赖 `-D` 门。Gaussian feature 保持显式 opt-in，纯计算 CLI 在业务 owner 打开之前分派并拒绝混入 owner 参数。完整请求、原 native 帧和成本事实仍不授权业务提交。

本次门之前补回固定基线的 736 份必要工程原件，包括根 `.cargo/config.toml`，并完整核验 17350 文件；原有 16614 份物化文件保持一致。缺失的纯研究资料按正常 sparse index 语义处理，HEAD/原对象身份和 fmt 规则未改变。由于工程配置补全，R1 的 metadata/fix 成功没有继承，本轮重新执行全部对应门。

两锁保持：Cargo.lock SHA256 `4eb8cbb2839eca79d043e7d7b283115122a491fb25f1d13fbff915a2ff9b3b39`；MODULE.bazel.lock SHA256 `c7f79fbc5eb3b15d46ef9c7bac7174d19723f8935560da26917cc495fb187f6a`。独立必需的 Bazel 9.2.0 锁/依赖门已实际退出 0，锁无差异；这不是 Bazel 构建或测试通过声明。

正式 HIA 192 模块、2 平台固定点/链接构建是另一个已完成的原门，其新报告 SHA256 为 `092b356277748b0a60ec176ffa5f3a7b26b37da1f90f1f596e0d3635f0dda0ce`。本次 Rust/worker 门绑定并前后核对该完整产物，没有新增 HIA 编译调用；不能把旧 191 模块资格代替此处的 192 注册版本。

## 实际耗时与保留的失败

| 原命令 | 秒 |
| --- | ---: |
| locked/offline metadata | 1.003 |
| 原双包 fix | 32.466 |
| fmt / fmt check | 0.400 / 0.400 |
| 原双包 Clippy | 152.032 |
| 标准 worker 构建 | 319.338 |
| 测试命令，含测试产物构建 | 253.601 |
| nextest 报告的测试执行时间 | 1.825 |

包装器在写最终 RESULT 前记录 776.139 秒；这不是外层保管结束后的完整总成本。表内来自同一次原 CALLS，不把 1.825 秒混写成整个构建/测试命令耗时。

此前 current19 R0 因过宽的同 UID 进程可见性检查退出，R1 因缺失原工程配置/对象在 fmt 退出；源补全过程的两次线程资源失败也保留。恢复使用原任务生命周期、原 Cargo 合作锁及源/旧 ELF 前后守卫，不要求绕过无关进程访问控制，不声称对任意非合作同 UID 写入者有强隔离。原失败及旧 18 项资格不改记为本轮通过。

## 原件与后验核验

原闭合 ZIP 为 2660211 字节，SHA256 `55f405bf6bfc38ce101b6ae56198e6bf9eb9025bcda1c3ba1b53e6e9001d86d8`；57 个成员包含 56 份清单载荷，全部 SHA、长度及 CRC 已从保存件重新核对。权威 outer0、完整 stdout/stderr、磁盘 RESULT/CLOSED、12 个原命令、完整 19 项 JUnit、源码和 before/after 守卫一致。完整私密包已保存在 Library。

原结果摘要对 stdout 行前缀的检查未去缩进，导致 observation 列表为空；原摘要保留不改，从完整 stderr 另外读回 6 条记录/8 个观察。首次后验脚本误写 7 条标签，已保留这次检查错误并更正为原日志中的 6 条；没有重新构建、执行测试或运行 worker。

此资格不自动覆盖后续主线或另一个 118 文件组合，后续组合必须使用本次最终 14 件受测字节并建立自己的相应门。完整 1712 字节模型身份、原选择 receipt 和下一真实任务 fresh seed 的业务采用仍是独立待接入范围。
