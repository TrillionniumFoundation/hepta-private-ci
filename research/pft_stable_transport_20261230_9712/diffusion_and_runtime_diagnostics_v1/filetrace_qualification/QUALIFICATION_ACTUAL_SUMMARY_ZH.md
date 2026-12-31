# Filetrace 八组资格实际结果与归档范围

本次唯一新资格由 root 执行，8/8 组通过，5/5 实际 subtest 通过，failure/error/skip均为0。原 wait4 正常收到 exit0；完整子进程成本可用，terminal_unknown=false，cleanup完成且未发送清理信号。归档阶段只读这些原记录、核字节与打包，0资格重跑。

## 费用

原wait4：CPU user 0.315729 s、system 0.070065 s，合计约0.385794 s；child wall含收尾约0.394857492 s，峰值RSS23068 KiB。父CPU 0.022906812 s、wall约0.411784436 s、峰值RSS14208 KiB；父计时截止最终JSON序列化/写盘前。CONTROLS中更短的body时间只覆盖测试入口内部，不用于替代完整child费用。外层看门狗/服务成本没有独立原记录，本摘要保留null，不推断为零。

原资格读取77次全部完成，共1143635 B；6份本次源码、29份上游来源及两个freeze前后相同。实际子限制为CPU10/15秒、AS512 MiB、文件64 KiB、NOFILE32、单CPU、nice15、core0。guard记录2次预期的未绑定本地缓存读取拒绝，随后使用固定原.py；没有其它拒绝。

## 实际覆盖

八组涵盖模块名映射、路径/输出过滤、流分片与幂等finish、流量/行界、128候选界、严格JSON、模拟pidfd身份、模拟cleanup终态。pidfd/所有权/清理采用mock；real_kernel_lifecycle_exercised=false，normal_operator_cli_exercised=false。没有strace/SDK/auth/plan/model或旧suite执行，也没有改动旧UNKNOWN。

kernel_lifecycle_probe.py及其提案保留在冻结源码闭包中，仅被读/hash，没有import或执行。生产3源码的远端staging由root另行保留；本归档不重写、不调用远端，也不把staging或本mock资格解释成内核/normal-plan通过。

## 原始证据

- QUALIFICATION_OPERATOR_RECEIPT.json：12746 B，SHA256 85b0f29420b17143f2a481a5252757a066981109312b1b23b3610339cc2c5f2e。
- CONTROLS.json：2607 B，SHA256 c42ca33a18966bc5e46f2a2bbf1d242204aa5e88a70d90d84a4b9a32cb21bd1d。
- child.stdout：128 B，SHA256 28cf683a38b94cd7046ae09db92f1e287532163429b7f443bbe7b98995eaa82a。
- child.stderr：956 B，SHA256 bafa4bf19db6cdb20e2908b3d98d907480af50bf4d9025972ec97ae6af46f9e9。

完整包保留全部源、两freeze、root准入、原请求和上述4实际原件。原文件不被摘要或重建记录替换；机器摘要中的数值以原receipt为来源。
