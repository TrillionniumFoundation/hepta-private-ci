# Extractor v4：终态持久化、调用计数与依赖冻结

本目录按外部审查 R1、R2、R3 修正后续提取器。修改建立在独立 v4 文件上；实际完成 98 次前向的 v3 源码、执行计划和科学产物均保持原字节。本次执行只有三个标准库故障检查，没有导入 NumPy 或 Torch，没有加载模型、执行完整前向或调用云端计算。原 v3 的真实执行结果不能标成 v4 的执行结果。

审查来源为仓库 `TrillionniumFoundation/hepta-private-ci` 的不可变 commit `e91621cafe1adb7803bbc756382a2e665b0e3654`，文件 `research/pft_stable_transport_20261230_9712/lineage_failure_and_extractor_audit_v1/external_extractor_0053/EXTERNAL_CHECKPOINT_EXTRACTOR_PEER_V1_ZH.md`，Git blob `da683017fff2c7985e83650e6fcf989eeb0887d2`。该审查针对较早的准备快照；其当时的零执行描述不覆盖随后实际完成的 v3 提取。

## R1：终态文件写入失败后的有界日志

`Receipt.terminal` 对 `terminal.private.json` 只尝试一次独占创建。写入、关闭、序列化或预算检查失败时，内存状态转为 `FAILED_TERMINAL_PERSISTENCE`，返回 `False`；即使原请求是完成态，主程序也返回非零退出码。第二次调用不会覆盖、补写或重复创建已经部分写入的终态文件。

失败后用 `PFT_TERMINAL_FALLBACK ` 前缀输出一个 JSON 投影，包含六个已观察计数、原始异常的类型和截断消息、终态异常、最后阶段及已观察资源成本。不把未知剩余工作补成零，也不把日志输出成功写成科学执行成功。

日志先尝试 stderr，再尝试 stdout。单个编码记录最多 8 KiB；每个描述符最多八次非阻塞写调用、每次最多 4096 字节，共享一秒的重试截止时间；两描述符累计实际写入量最多 16 KiB。部分 stderr 写入后若改用 stdout，可能存在一个不完整的前缀片段，完整记录由接收端按前缀和 JSON 解析。该边界约束 Python 层的写入与等待；任意内核停顿、进程被 SIGKILL/OOM 杀死、两个日志描述符都不可用时，仍需外部监督进程记录退出状态，无法承诺进程内日志一定到达。

真实故障检查在两个隔离子进程中执行：一例已有输出验证异常，另一例请求写入完成态。两例都先实际写入 64 字节的临时终态文件，再注入 `ENOSPC`。结果均为一次文件写入尝试、部分文件保持不变、返回失败、stderr 完整记录已观察计数，日志长度分别为 895、877 字节。第一例保留原始 `ValueError`；第二例明确记录“原请求完成，但终态持久化失败”。这里的 loader/forward 回调只返回字符串，所有记录带 `STDLIB_CALLBACKS_NOT_MODEL_EXECUTION`，不是新增模型执行。

## R2：尝试、返回、验证分开计数

| 字段 | 精确增加时点 |
| --- | --- |
| `model_load_attempts` | 调用原 loader 之前 |
| `model_loads` | 原 loader 返回之后，验证之前 |
| `validated_model_loads` | loader 结果通过 base identity、CPU/FP32、原 Laya 代码检查之后 |
| `full_forward_attempts` | 调用完整 cell 之前 |
| `full_forwards` | 完整 cell 调用返回之后，输出验证之前 |
| `validated_full_forwards` | 捕获张量 shape/dtype/finite、action 一致性和记录构造完成之后 |

两个原 returned 字段的含义保持不变。新增 `checked_call` 将三个时点集中在同一处。完整提取的完成门要求 returned 与 validated 都达到两次 loader、98 次完整 cell 调用。

`validated_model_loads` 不等于父 adapter 已恢复；恢复仍由独立阶段报告。`validated_full_forwards` 不等于对应 NPZ 已持久化；数组聚合和文件写入仍可随后失败。hook 内异常发生在 cell 调用尚未返回时，也只计尝试。上述计数是进程已观察的边界，不能在进程任意指令处被杀死后推算未记录的返回事件。

标准库检查分别对两类调用验证：验证器拒绝后计数为 `[1,1,0]`；随后成功调用后为 `[2,2,1]`；第三次操作在返回前抛错后为 `[3,2,1]`。在验证器内部直接观察 validated 字段，确认它没有提前增加。

## R3：完整已安装版本集合必须声明并匹配

`DEPENDENCY_BASELINE.json` 从原运行准备的 `requirements.resolved.lock` 提取 39 个 wheel 依赖的精确版本、文件名和 SHA256；原 lock 的 SHA256 为 `d328ba41e5ca0e0d99b7d8bc0dd7d09438b2680befde58e7b0142fcdc7dcc249`。v4 将这 39 个版本作为不可省略的基线。它们是已有安装锁的证据，不是本次新读取的远端环境清单。

新计划必须同时提供 `execution.expected_package_versions`、`execution.expected_python_version` 和 `execution.expected_runtime_versions_sha256`。版本 map 必须含基线 39 项，并逐项列出实际环境中的全部额外 distribution；pip 或其他 bootstrap 工具没有隐式豁免。名称规范化为小写、连字符形式，版本是精确字面值；Python 精确到 patch。

版本集合身份按下式计算，JSON 使用源码 `canonical` 的排序、紧凑分隔和禁止非有限数规则：

```python
sha256(canonical({
    "python": execution["expected_python_version"],
    "packages": dict(sorted(execution["expected_package_versions"].items()))
})).hexdigest()
```

`preflight` 强制检查声明完整性和集合身份。科学入口完成原外部 admission 校验后、导入 NumPy/Torch 前，用标准库 `importlib.metadata.distributions()` 读取实际完整 distribution 集合，拒绝缺项、多项、重复规范名或版本差异。结束时再次核对。`--validate-only` 只验证声明及已有输入元数据，不能据此声称远端环境已合格。

原 v3 六项版本计划不能直接用于 v4。后续若需要实际运行，应先在获准的目标 runtime 读取完整元数据，冻结新计划和 v4 源码哈希，再走原 same-PID admission、资源限制及锁继承路径。本目录没有捏造实际 pip 版本，也没有生成一个假装可运行的私有 v4 计划。

依赖检查使用 mock metadata：39 项基线加合成 `pip==25.1` 的 40 项集合通过；缺版本 map、缺传递依赖 filelock、缺 Python patch、错集合哈希、实际缺依赖、未声明额外依赖和版本不符均拒绝。`25.1` 仅为测试夹具，不能抄为远端已观察版本。metadata 版本一致也不等于全部已安装二进制逐字节一致；wheel 来源锁、原 Laya 代码 blob 和外部 admission 仍是各自独立的证据。

## 保留范围与成本

`HARDENING_CHECK_RESULTS.json` 保存三项真实执行结果、故障日志投影和测试源码哈希。本次 wall 为 1.321499992 秒，父进程 CPU 为 0.059498194 秒，两个故障子进程 CPU 合计 1.287208 秒。模型 loads/forwards、物理 worker、云端计算调用均为零。

修改前后核对了原 `feature_extractor_v3` 和 `actual_extraction_v3` 下 39 个文件，全部 SHA256 一致。v3 source 身份仍为 `730b1aeedcb3467e3c6528e8ce0b8edd28c80fd0aaf6de23b8cb24bac3d74e28`。复制的 wrapper、verifier、产物预算文件均与 v3 逐字节相同，科学 source/data/parent/base 常量也相同。

科学数组 key、32 training +16 protection +1 development、两父、98 次完整前向计划成本以及不读 development label 的限制保持原定义。每个 NPZ 的 4 MiB、NPZ 加终态的 8 MiB、终态 256 KiB 上限不变；原声明 shape 的保守总预算仍为 7,347,284 字节。日志 fallback 不属于 NPZ，另受上述日志界限制。资源协议仍为一 CPU、nice 15、8 GiB、科学 wall 900 秒及外部 960 秒监督边界。

本目录完成 R1/R2/R3 的源码修正和最小故障路径验证。v4 实际环境资格、v4 新 admission 和 v4 科学执行均未发生；本次不重跑已经存在的 v3 科学结果。
