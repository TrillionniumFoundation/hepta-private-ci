# 有理数赔率选择器：原生执行与完整制品回收

## 已观察结果

原始 GitHub Actions run `50186452758`、job `154772329627` 在固定源码
`c48dc9df0021443679094df8d0fbedfa1fdf134e` 上成功完成。两个赔率为
`20085/1000` 与 `20086/1000`，分别位于理想 `exp(3)` 两侧。

每个赔率执行 415 次 native 和 415 次 VM 调用，合计各 830 次；其中
每组 380 个有效输入、35 个无效输入，13 个比例并列案例、14 个规范高集合案例。
15 类 Python 边界输入在进入 native 前被拒绝。全部已完成案例的精确
Fraction oracle、native、VM 与 wire packed word 相同。

两个变体各有 173 条 core 操作，每次 VM 实际为 175 ticks；native frame
为 1536 bytes。两个原始共享库均为 17,832 bytes。它们直接生成机器码、
使用系统链接器链接，未采用 C/Rust/LLVM 代码生成。上游生成器的
`native_emitted_not_executed` 描述生成阶段；本实验另有实际调用和逐例结果。

packed word 在原始结果中均使用规范十进制字符串。回收中直接检查了所有
830 条记录，含大于 `2^53` 的奇数；两个全合法 mask 的实际值分别为
`11866129690858563` 与 `11866679429895299`。未将这些结果经 JavaScript
浮点数转换。其他 mask 也出现大奇数，完整列表保存在 readback JSON。

## 资源与格式检查

内层 parent 实际 publication 前墙时 8.548445194 秒，观察到总 CPU
8.477052 秒，已回收子进程峰值 RSS 31,404,032 bytes。原预算保持为
60 秒 whole wall、20/21 秒 CPU、256 MiB address space、单 CPU、nice 15、
8 MiB 文件限额及 2 秒清理；原 phase exit0、group absent、无超时或自动重试。
外层 native phase 为 8.606528284 秒。不同计时范围分别保留，不能混用。

实际执行 `just fmt --base c47a71b1cf2ca99fbee0421c65c5229427c0525a`，
退出0，随后 `git diff --exit-code --` 退出0。其原 stdout 为无归属需要格式化
的已改文件；这证明实际入口被调用，不代表 experiments Python 被 formatter
检查。它也不覆盖该源提交之后的修改。

## 完整原件核对

artifact `17180801437` 的 ZIP 为 1,003,244 bytes，SHA256 为
`dde9e78e8c6da114a55da7e84621b1a69e91a94a32cdae9fff5cf42667a1685b`，
与 GitHub 原上传记录一致。全部 127 个文件实际读取，解压总量为
5,109,661 bytes；外层126项、内层80项清单的 bytes、SHA256 与 Git blob
逐项相符。56个固定上游源文件和42个已加载模块的记录也逐项匹配。

此目录保留原始结果、两份清单、实际格式与原生回执、4个机器码文件、完整
830行结果，以及独立回收核对。ZIP 原件保存于本次工作区；输入与上游源
原字节已由固定源码和 bundle 标识，不重复提交相同源码副本。原清单生成时
尚未下载，因此原字段 `downloaded_*_verified=false` 保持不动；后续下载
核对由 `full_zip_readback_verification.json` 单独记录。

## 关闭范围

本结果关闭两个固定有理数赔率内核的有限输入 VM/native/oracle/wire 一致性
和完整制品回收。没有新增模型调用、训练或自然多模态质量实验。所有输入
的机器证明、173操作后端 refinement、SafeCore、生产 worker 接入仍不由
这组有限比较推出。真实动作价值、区间量化、连续赔率误差与共享策略投影
需要在各自边界继续验证。
