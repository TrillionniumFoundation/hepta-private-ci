# 条件原生恢复 v2：只修正外层限额兼容性

本协议在 v2 执行前冻结。v1 的协议、五份源码、原结果和事件原字节保持不变；v2 使用新目录和新版本固定幂等 key，尚未部署或运行。它仍是已知历史结果的接线回放，没有新样本、标签、参数提案、模型前向或 HIA 编译。

## 1. 已证实的 v1 失败

v1 原 job `1a2c564f431-49c7-1d745` 为 failed、exit 1、output durable。实际发出一次 native patch，取得完整 `isError=true` 回执：`cannot establish model parser resource limits`，底层为 EPERM。HIA ABI 调用 0、restore 调用 0；未得到成功的候选工件回执。Rust stdio 通过正常 EOF 以 exit 0 结束，同 config 前后均无其他 owner，输入、源、binary、config 最后身份门全部通过。

固定 source commit `2d6af0fc259986e2a048c1fc783b800fe987805f` 的 `rea_model_worker.rs` 依次设置 AS、CPU、NOFILE、CORE、FSIZE，均将 soft 和 hard 设为同一目标。FSIZE 的目标由 `rea_model.rs` 常数给定为 64 MiB。v1 harness 在启动 stdio 前把自己的 FSIZE soft、hard 都降为 16 MiB；子进程继承这个硬限额时，worker 的 64 MiB 请求必然与之冲突。

原错误文本没有记录 resource kind，原 v1 进程已结束且没有逐项限额快照。因此不声称已经追溯证明**第一个**失败的 syscall 就是 FSIZE，也不排除其他更早的继承限额。本次修正依靠确定的兼容性矛盾，并在 v2 发起任何 native mutation 前核所有五项。

## 2. 当前继承值的只读证据

独立只读 job `1a2c56ba221-49c7-1d7fd` 使用同 x230、同 Python、同 cwd、512 MiB/CPU 100%/nice 10/180 秒包络，只调用 `getrlimit`、读取自身 `/proc` 与 cgroup。它没有 setrlimit、没有启动运行时或 parser、没有模型/patch/HIA/restore 调用，也没有脚本文件写入。原终态 succeeded、exit 0、durable。

`INHERITED_LIMITS.public.json` 保留原 stdout 字节，SHA `8f613ca97d0141af34ab0c33ef56d8ce5d254daabbc3094b7142cd094d0a66fc`；原执行回执 SHA `ecebfed63c7378ad77c3e66de334d37e281c5d6cf59a391c373f575f22afa938`。这是当前新进程的读数，不是原失败进程的追溯测量。

| 限额 | 当前继承 soft / hard | v2 外层处理后 | 原 parser 自设 soft / hard |
| --- | --- | --- | --- |
| AS | unlimited / unlimited | 不改变 | 768 MiB / 768 MiB |
| CPU | unlimited / unlimited | 不改变 | 25 秒 / 25 秒 |
| NOFILE | 1024 / 1048576 | 不改变 | 64 / 64 |
| CORE | 0 / unlimited | 0 / 0 | 0 / 0 |
| FSIZE | unlimited / unlimited | **16 MiB / 64 MiB** | **64 MiB / 64 MiB** |

当前读数均容纳原 parser 目标；v2 不依赖这份快照永远有效，而是在自身进程内重新记录修改前、修改后五项，并检查每个 hard 为 unlimited 或不低于相应原目标。任何不兼容即停止，不调整 AS、CPU、NOFILE 来绕过外部限制。

## 3. 唯一实质修正及不变条件

v2 保留 harness 的 FSIZE 软限 16 MiB，仅把其自加硬限改为 64 MiB，使原 worker 可以按照原代码设置自己的 64 MiB。原 binary、parser 源和 parser 自身限制均不变；没有修改生产 config、policy、owner、模型字节门或权限。cgroup 512 MiB、CPU quota 100%、nice 10、单核 affinity、180 秒外层/150 秒内部时限均不变。parser 的原 AS 768 MiB 与外层 cgroup 512 MiB 是不同限制，后者仍然生效。

源差异另存 `SOURCE_DIFF_FROM_V1.patch`。五份主源码中 bootstrap、native transport、历史质量计算三份完全同 SHA；support 只更换 v2 任务目录；engine 增加限额快照/兼容门并修正 FSIZE pair，另更新结果 schema 与客户端版本。全部文件小于 500 行。14 个科学与工件输入的字节数、完整 SHA 与 v1 完全相同，共 350,128 字节。

## 4. 固定回放和分支

基线仍为 child `94a8a227…ee0`，候选仍为原 24 臂无保护直接解 `39f85685…8a68`；复用完整 CPU 结果 `ec608408…78bf` 的原顺序索引 `[0,15,31]`、标签 `[3,3,1]`，原 HIA ELF `33729b78…73bb` 不重编译。

只允许一次 native patch。必须核本次真实返回的 artifact ID、实际 private artifact 路径、完整 9,988 字节 SHA、768 个 A3 元素及其余字节不变，然后才调用固定 15 次 HIA ABI：2 begin、6 row_first、6 add、1 decide。已有 fixture 的结果已知为 0/3→0/3，这仍不计为新模型评估。

先保存 HIA 原 decision word，再按低 8 位分支：有效 status 0 才把本次 patch 的实际 ID 交给一次 native restore；status 1、2、非法状态或 ABI 失败均不激活、不恢复。restore 后核实际工件的全部 9,988 字节回到原 child。已知 word `0000000703000000` 只在实际分支结束后作资格比对，不代替 HIA 选择分支。

RPC 超时或回执丢失仍记 UNKNOWN_PARTIAL_EFFECT，不盲目重试、不猜旧 ID。finally 没有 restore；只清理本脚本创建的 stdio 进程，要求正常 EOF exit 0。已有 owner 存在就停，不清 owner。真实 `reused` 如实记录，所有工件仍隔离，没有 active pointer。

## 5. 解释与执行门

整体是 **Python 外层条件控制、HIA 数值决策、Rust native 工件操作**。不是新 MCP 质量路由、可信外部执行证明、生产自动恢复资格或模型能力提升。Rust receipt 原 `behavior_evaluated=false` 等字段不改写。私有权重、请求和完整私有路径回执不公开。

v2 必须经过根对这份新协议和差异的审查后才可暂存并唯一执行。v1 失败、当前只读限额快照与未来 v2 必须分别计数；不能把 v2 写成原失败任务的透明重试或隐藏先前 patch 拒绝。
