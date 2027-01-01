# PoUW HIA 本地独立 build/link001

根的8件主源原字节保留。这里只编译根已机械生成的 pouw_anytime16 汇编/Core；不重新作者生成、不准备数值输入、不加载新库、不执行VM/native/reference。原EM库无新symbol资格。

固定编译器 commit 4959d90065628ef211531e7272e74d4f980d11b3，真实root tree fdff72db1a19bb025a975bceb5e6e7366ddf7549；已按manifest从原Git逐项读回335件、5,080,659B，全部长度/SHA/Git核对，独占本地compiler_snapshot又逐字读回。读取源不等于重新审阅全部335实现。

新任务使用本地Linux Python3.12.16与GNU ld，不使用x230旧库或安装MCP profile。原x230只读readiness job 1a2d069fb3a-17916-cfc为UNKNOWN，原请求/回执保留，绝不重派；它没有授权/启动新编译。远端build原草案尚未dispatch，改用本地是一个新的明确host构建，不是重复未知编译。

## 源码差异

完整上游EM build脚本保存；相对差异 7hunks、+20/-13。变动是任务说明/schema/程序名/文件名/新导出、单CPU affinity核验、GNU timeout二进制前后pin。原source_check、335身份、导入来源、编译API、原始命令日志、信号mask检查、CORE0/nondumpable、每进程CPU/AS/FSIZE、失败report、独占输出与前后源核验保留。完整原计划仅作旧合同证据，不冒充本地准入。

assemble_program一次，原JSON verify_program一次，as_dict必须相同。显式emit一次，object publication一次，shared publication一次；原API内部成功预计再发射两次和两个ld命令，成本如实保留。输出应有本次 emitted_object.o、pouw_anytime16.o、pouw_anytime16.so 与原API回执；不预设它们等于旧host哈希。

## 实际资源条件

本地可读取Python、ld、loader、libc、GNU timeout的字节身份，见LOCAL_SOURCE_RESTORATION和计划。cgroup memory.max/cpu.max不可读，不声明沿用远端512MiB aggregate门或CPU quota。当前方案保留每进程AS512MiB、CPU20/25s、FSIZE4MiB、内层30s POSIX timer；在进入编译前将affinity固定CPU0并读回。它限制同一CPU上的执行，并不是CPUQuota字段的替代证据。

外层使用已核/usr/bin/timeout GNU9.7，45s发TERM、5s后KILL；其完整argv在请求。stdout/stderr通过独占新control目录保存，工具权威exit单独留存。新.so没有被加载。原编译器ld每次15秒timeout及原parent-death guard保持。有限源可读的正常生命周期不被描述为敌对代码完整隔离或任意平台故障下无孤儿保证。

输出单件4MiB、累计应用检查8MiB；没有文件系统配额承诺。所有START/intent/原报告/命令日志/前后身份保留，异常不自动重跑。强制终止可能只有已落盘前缀，不凭RESULT存在就算外层成功。build之前需create-only物化源、静态AST、源/plan全部核对及输出不存在，再由根审阅后单次派发。

## 数值门另行冻结

成功后先全量保存新目标/库与实际外层终态，然后绑定本次新库做37数值（37VM+37native）和8ABI。所有VM返回在native前落盘，native入口前intent，全部主序列seal后才进入Fraction参考。原37+8字面输入不改，旧65,536枚举绝不重跑；新有限门仍不能称生产PoUW、真实收益或完整编译器refinement。
