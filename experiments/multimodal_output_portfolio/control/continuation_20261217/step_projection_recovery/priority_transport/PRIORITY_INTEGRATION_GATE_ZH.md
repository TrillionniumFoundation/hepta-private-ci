# Priority wrapper 薄适配的首次窄工程门

状态：源码候选；尚未 AST、import 或运行。当前 primary 离线，因此不以旧 T1–T8 回执代替本门。本协议在首次执行前冻结；原科学源、18 cells、17 个输入 pin、167 件科学文件、已有 bytes reader/writer 均不修改。

## 1. 本门覆盖什么

这里只验证普通文件镜像、阶段日志/进程组收尾、wrapper 的成功与失败分支。它不下载输入，不运行原 prepare，不启动 step-projection，不调用 Colab/Kaggle/provider，不读取实际科学数组，不创建真实执行/终态/provider 三锚。

镜像使用已审的真实 `PreparedExports` 与 `CopyMirror`；源文件来自本门固定六文件快照。wrapper 胶合测试加载真实模板的函数，但 `load_bundle`、prepare/science 阶段及 pack 均明确替换为合成 stub。17 个 tiny 文件只检查字段结构、逐字节身份检查的到达点与一次调用顺序，绝不声称通过原真实 17 个 SHA。合成对象不会交给任何 provider 或科学审阅器充当真实回执。

模板机械单文件的逐字渲染一致性已由独立原 AST/pin/render 回执 `f21acd2945b26af5b0a085dac9a20e3a543b4880` 覆盖；本门不执行机械 bundle，也不 import 内嵌的旧科学包装器。它不重新证明 BUNDLE 的来源。

## 2. 固定 I1–I5

| 组 | 固定工作负载 | 成功/拒绝条件 |
| --- | --- | --- |
| I1 | 实际创建全部30个 work 占位，更新一个alias，再发布完全相同字节 | private/work 字节相同且 inode 独立、nlink=1；只有首次变化发生一次复制；最后30件与期望相同；逻辑占用公式成立 |
| I2 | 只对 work 目标的 `os.replace` 注入 ENOSPC 型错误，private 发布照常成功 | 旧 work 占位保留，private 新字节存在；错误锁存；本任务镜像临时文件清除；最终检查拒绝 private/work 不一致 |
| I3 | 7个固定 wrapper stub：success、input_changed、prepare_throw、prepare_alive、science_alive、mirror_latched、after_emit_deadline | 仅success返回0；所有阶段前30件存在；17个合成输入改变时不能启动science stub；未知/未静止组不调用pack；pack声称成功不能覆盖mirror失败；emit之后越600必须非0 |
| I4 | 3个实际短 Python stdlib 子进程：正常输出、stdout 4096字节、stderr 4096字节 | 正常输出精确为 `ok`/`err`；两种overflow仅保留各自128字节的x前缀且拒绝；三者group实际消失 |
| I5 | 3个无真实进程的故障模拟：leader退出仍有group、cleanup超限、最终日志hash越deadline | 拦截Popen/kill，不使用模拟PID发信号；存活后代组必须进入kill；所有等待不扩张最初2秒cleanup；cleanup超限或最终hash过时均拒绝成功 |

I3 明确断言完整 prepare/science argv、原 source-manifest SHA 常量及 65/480/487/590/600 时间合同。科学 argv 只保存供比较，绝不执行。主生成预算、源路径和参数没有因为 stub 变成可以执行的替代科学协议。

I3 的 `after_emit_deadline` 保留一个必要时序事实：最后一条 stdout 可能在结束观察之前仍写了 complete=true，而随后实际退出非0。因此消费方必须核对权威终态/退出码与完整交付链，不能只凭某条先前 stdout 宣称 wrapper 成功。本门要求该分支非0，不修改生产时限。

I5 的 mock 对象和真实 I4 严格分开。模拟 PID `987654321` 只传入被替换的 Python 函数；实际 `killpg` 不接触它。mock 使用上下文管理器还原。模拟失败记录不是某个真实云/本地作业状态。

## 3. 输入身份与一次运行资源

verifier `verify_priority_integration.py`：
- Git blob `d1b54c948194587cd59eef28bb5d0c1cbba7d157`。
- 17600 bytes；SHA256 `c38373649a844dc661504fa692b81c63db67aa06cbaf6b96b91bcd2c41c62dc6`。
- 367 行，当前未 AST、未执行。

bounded runner `run_priority_integration_bounded.py`：
- Git blob `492c7ec0bd0cd9aa399ee9c264c8aa47b7b52951`。
- 13049 bytes；SHA256 `83f2df0b42c3f644ce6a3c0cb4c627245e630947784a49a6c287d4f56c2f5ede`。
- 232 行，当前未 AST、未执行。

runner 固定六文件 pin：common、writer、mirror、phase、wrapper template、verifier。先在新 create-only 输出目录复制普通文件快照，再比对原件与快照；仅从该快照运行 verifier。runner 自身原字节、执行快照和六文件在前后均再核对，不借目录名推定身份。

每个候选模块使用同一次已核 hash 的 bytes 编译，并保存这些不可变 bytes。I3 的各次隔离模板实例仅编译这份已准入内存 bytes，不二次读取路径；前后文件核验仍保留。此修订只关闭模板第二次读取的身份间隙，不改变 I1–I5 工作负载、阈值或资源。

仅允许首次一次本地工程执行：Python 3.12.16，`-I -B`，optimize=0，单 CPU affinity；verifier 地址空间256 MiB、CPU软/硬5/6秒；整个 gate 从读取输入到写完初始receipt的墙钟10秒。末尾receipt写后再观察，超限降为失败并非0；失败改写不声称硬实时完成。若初始环境/源不符合，记录失败并停止，不改输入/阈值重试。

清理窗口最多以同一起点计2秒，在发kill前开始，不重置；等待按剩余窗口clamp，观察到超限也失败。父级监督程序、文件系统操作和内核调度不被RLIMIT解释为硬实时保证。3个实际短日志子进程继承 verifier affinity/内存限制，只执行固定 `os.write`，没有sleep/网络/模型。其单phase截止2秒；未知后代/cleanup边缘用无真实进程模拟覆盖。

示意首次命令（未执行）：

```text
python -I -B run_priority_integration_bounded.py --source-root FROZEN_SIBLING_SOURCES --out NEW_CREATE_ONLY_RUN_DIRECTORY
```

## 4. 小磁盘负载与保存范围

为实际文件 fixture 使用独立缩小的 `Budget`：total=2 MiB、part=65536、payload=49152、aliases=65536、index=32768、delivery=8192、stdout/stderr各8192、optional manifest=4096。这只用于小文件fixture；生产冻结预算512 MiB没有更改。镜像仍按该fixture预算独立检查 `2B+2K` 的逻辑文件字节包络，约4.13 MiB；它不是配额预约或文件系统物理开销证明。

真实构造文件只有30件占位与tiny文本，未填充到预算cap；工作目录位于本次输出目录内的 `TemporaryDirectory`。正常返回或Python异常会移除这一临时fixture树；异常/强制终止的清理效果只按实际记录。不得宣称整套中间文件永久保存。合成原stdout/stderr前缀由测试精确比较，完整结果保存其SHA/长度；不把已清理的内层日志当作交付文件。

外层 stdout、stderr、verification.json、child_limits.json、receipt.json、固定source_snapshot、runner_snapshot.py留在本次create-only目录。若verifier在中途失败，可能只有外层stderr/退出码/receipt而没有完整verification；不补造成功结果，不以旧回执替代。

## 5. 通过后仍不能声称的结果

这5组不能证明真实17输入已准备、18格科学已完成、167输出能全部装入512 MiB、真实云数据可回收、metadata三锚有效、独立数值结果通过、全模态质量改善或全局最优性。新的 scoped numeric 接口有独立候选门；真实 provider 执行与数据回收仍需正常准入及原件链。

原T1–T8的181文件roundtrip不重跑，本门的实际进程数只包含3个短日志子进程和1个受限verifier，不是新科学实验。
