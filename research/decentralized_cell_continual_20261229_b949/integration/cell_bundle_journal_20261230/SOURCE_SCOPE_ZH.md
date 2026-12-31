# Bundle owner 持久回放：第1阶段源码

状态：**SOURCE_ONLY / NOT_COMPILED / NOT_RUN**。固定生产父1c8fd07d2ebb044cb909b44277afbf24723068c4。当前715eeac资格源码不变。

新增的 CellParameterBundleJournalV1 只负责 bundle 历史。旧内存 owner、CJ03/Temporal split、Artifact publication、Memory、来源权限、现有采用和消费入口都未改动。没有新依赖或锁文件变化。

## 真实顺序与恢复

create/open 使用原 CreateOnlyArtifactFile 和 storage::lock，分别独占原 journal 与独立 witness 的 regular file。宿主负责原文件身份、CURRENT witness、文件名和父目录的持久性。

publish 先有界编码完整 request，再 clone 原 owner 并调用原 publish；写完整 request+receipt 帧、sync_all、实际 witness CAS+sync_all、核 witness，最后安装内存 owner 并 ACK。操作ID独立保存，绝不从bundle ID推断。相同历史操作仍沿原owner返回 IdempotentReplay，不追加帧或重装旧current。

冷open完整重放每条原request并核**完整原receipt**，不是只验hash。原witness覆盖的所有历史必须存在，才可修复未确认的不完整尾部；完整坏帧、错误receipt/CAS、已确认历史缺失不修复。修复前复核witness与文件长度。一次未确认的完整帧可恢复；超过一帧违反该writer失败后关闭的协议，拒绝。sync/witness结果不确定时关闭使用，不能声称rollback。

FileCellBundleJournalWitnessV1 是实际文件实现，create与open分开；空或不完整原witness拒绝，不能自动建替代文件。CellBundleJournalWitnessV1 是宿主信任的持久CAS契约，公共digest不是权限。宿主同时回退两份有效旧文件、非合作写入者越权改同inode，不属于本地文件锁/witness的保证；这里没有远程共识或新授权。

## 硬界和成本

原owner最大4096条；wrapper配置1..4096。每帧最多32KiB、StableId沿原128字节profile、manifest为实际3个组件。journal最多64MiB；witness header72字节、每条104字节。live publish的原owner clone成本随历史增大；cold open完整回放。没有性能测量、O(1)历史或大图扩展性主张。

## 待执行资格

四个codec控制和九个真实file/witness控制，共**13个顶层测试源码**：完整原请求/独立operation、全部截断与格式拒绝、receipt/CAS、rollback；原文件冷重开与旧ACK、拒绝/容量无写、原锁排他、witness前失败、真实witness持久后丢ACK、未确认尾部、已确认历史缺失、正文及重新计算hash的错误receipt、错误identity/空或损坏witness/超大journal。

故障wrapper仅位于测试文件，包住实际File witness；不是生产开关。尾部/损坏控制实际改写并sync私有临时文件。这些是close-and-cold-open和受控文件故障回归源码，不是已经执行的杀进程或断电实验。

计划的最窄原仓库命令（**未执行**）：

```sh
just test --locked -p codex-hepta-learning-artifacts --lib cell_parameter_bundle_journal --test-threads=1
```

应在本分支固定源的独立受支持Rust工作树/CI执行并保留13个准确名称、原日志和源码身份。不能混入正在执行的715eeac/52906582492。通过后按原顺序scoped fix再fmt，后处理后不复测；执行配置由根统一安排。

## 仍未闭合

未把新wrapper接成Cell state adoption，未增加联合bundle/state CURRENT；旧Cell journal定义仍冻结，原Native/external observation仍process-local。未增加public JSON到opaque来源构造器。原Artifact、Memory、训练源/下一源、实际选择与采用门保留。

本阶段不能记作整个两owner的崩溃恢复、生产采用或轨迹来源冷重载已经闭合。当前0Rust编译、0Rust测试结果、0新资格、0模型/MCP调用。
