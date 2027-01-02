# 新控制源静态审查与交付

## 状态和结论

SOURCE_ONLY。新source builder只构造文本和ast.parse。0 controller、0 scope、0 Rust、0 CI、0模型调用，0普通refs写入。原两次CI的测试结论没有扩大。
源码已具体修复已定位的虚拟地址额度和JUnit路径；最终运行可否在正常runner建立scope须由root审阅后的一次正常任务回答。
native同行尚未开始本wrapper完整代码独审；其早先纸面建议不能算本源码接受。Root为最终独立主审。

## 完整源码读审

全文原RUN_VALIDATION、validation_io、validation_process、validation_suite、WORKFLOW、RESOURCE；全文新wrapper、memory、改后owner/suite/workflow及builder。
未修改的effects/runtime_binaries/prerequisites与原8cf包严格逐字相同；本次不冒称重新审完其所有fixture或Rust语义。
完整before/after与unified diff均保留；上游完整源和精确新读范围分别列明。

## 运行层接合

- ScopeCommands只复用Controller.command，命令用到的全部字段已初始化；不调用其Git/effects构造逻辑。
- 外层child_setup只去掉新增中转的nice15，防止多加一次；实际owner加载原IO，原Rust每条子命令nice15不变。
- 外层核config/wrapper/owner/三helper，owner再独立核全部七helper；最终源after另保。
- 实际内存admission早于Cargo target和任何git/build/TEST；首个通过观察独立落盘。
- 只在owner完整退出、标准RESULT、双EOF/组缺席、末次内存验证、scope释放全部成立时成功。
- cleanup读取、kill、stop/show彼此独立；前项错误不跳过后项，首错和次错顺序保留。
- 原scope不存在检查及正常create-fail防止正常情况下复用他人unit。无法确认物理释放就失败，不称已关闭。
- 原file fsync/prefix规则继承；未新增父目录fsync或更强断电语义。

## 故障留存

memory.read失败保真实prefix hex和完整长度/SHA，并区分read首错与close次错。
OOM可能使owner来不及RESULT；已成功的ENTRY原件可保，外层保存实际exit/双流、可读scope events。若单位自动回收，末计数明确不可用。
输出超帽不增cap、不重发；原实际已写prefix保留。outer stdout故障另写EXIT_FAILURE，无法再写则尽力stderr并失败。
管理输出16KiB是返回后保留帽，不是管道预分配硬帽；监督者还有256MiB AS和原清理deadline，原被测命令仍逐块有界。

## 静态实际与恢复

a9c555和813cf2均是源码构造/AST-only；813cf2九份Python AST及原phases/build_inputs/changes/prerequisites/postprocess/format_base不变检查通过。
之后只读核对被CreateProcess明确拒绝，无session/PID，不计controller失败。环境重建后旧/home路径不再作为存在证据。
已从原Git8cf完整包重取十个before，并V8独立重建最终owner/wrapper/config/workflow，与此前本地builder输出SHA完全相同。
checkpoint ef1d49a1298b8ae2463c2b8bcc89203876b37f1a共25件305165B，whole-readback已同字；本完整包补来源、合同和diff，不再修改这批核心源。

## 发布边界

被测源码固定327f1947…；fda3873d…只是当前控制发布父观察，不是被测tree。
新operation为ndu-combined-rust-final327-282018-v2；marker source_commit须由root实际staging parent绑定，要求唯一父和只新增marker、原marker不存在。
新Python源各<500行，可按完整逻辑文件分批发布，最终freeze仅取完整源。不为行门压缩代码或删验证。
MCP30/30通过及其缺JUnit、未FIX/FMT原事实保持。此包不自动补MCP continuation，更不恢复不存在的XML。
