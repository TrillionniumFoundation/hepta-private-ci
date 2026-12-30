# 固定历史 HIA 拒绝到 Runtime 恢复：独立执行前源码审查

本审查只读取协议及五份源文件，未部署、加载 ELF、调用模型、启动 Runtime 或执行 patch/restore。结论仅是：在已声明的隔离历史回放范围内，未发现需要阻止该冻结方案进入根审执行的源码问题。实际调用、退出码、资源和工件结果仍须由后续唯一执行回执证明。

## 固定身份

协议 `PROTOCOL.json` SHA-256：`d51ce5086a9d0b8b04a1befab1567fefc96ac0a1695c242870fadedb0acb5e21`。

| 文件 | SHA-256 |
| --- | --- |
| run_replay.py | `2e3028f185736cdabe8863acfbd0605afa2dd469f12d25a8b20d5922e8b594a7` |
| replay_support.py | `210fe7c4a0b79ac2e9aae52e72de8886dd0e83e899a0e25346b6ee6a259ec597` |
| native_transport.py | `c7126c4256972cb0f07264b541e753123fc1125adc85f2f81729e11d2feecb51` |
| historical_quality.py | `429a1f0c4346c86a26213380a59795af3696830db21a31ed6c235d25e1692ba9` |
| replay_engine.py | `385d201145e881f6d434f7e3df8d4f0d7ae48e9849fc3834358e75250a075c57` |

采用原已资格 ELF `33729b7830501b2ca66a438543a2224ef48aa9328d481c47bd8e67ba047673bb`，不重新编译。既有 x230 Runtime binary 为 `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`，完整 source 为 `2d6af0fc259986e2a048c1fc783b800fe987805f`。这不是正在 CI 的 0d1 binary，也不继承新 FirstPassage guard 的资格。

## 实际工件与回执绑定

bootstrap 在导入四份 helper 前核对完整五源集合和协议指定摘要；运行前再次核 source、binary、config 与 14 个输入的长度、SHA、私有模式及单链接普通文件约束。原 9,988 字节 child 的完整摘要、Safetensors header、A3 的 F32 `[1,768]` 和绝对字节区间均被检查。

预选 768 条修改只在内存中检查其旧/新字节与目标候选完整摘要；没有 Python 候选文件生成步骤。实际候选须由本次 `weight_artifact_patch` 返回。`verify_artifact` 使用真实回执里的 `artifact_id`、`artifact_path`、`manifest_path`，限定到未改变的 configured state store，再读实际工件核完整 SHA、长度和私有文件属性。恢复调用使用该真实 patch ID，不使用旧实验 ID 或臆测的工件名。

候选的 A3 之外字节相同、新 A3 元素相同，源 child 保持原身份；restore 结果须与源 child 全部字节相同，候选完整 SHA 再核不变。Rust 原回执的 `behavior_evaluated=false`、`production_eligible=false` 和 `source_modified=false` 保留，不被历史 HIA 判定覆盖。

## 决策分支没有用预期结果替代 native 输出

历史绑定核 CPU result/protocol/execution 三件摘要、固定 child/direct 两个 adapter、原顺序 `[0,15,31]`、标签 `[3,3,1]` 和连续七候选，以及每项 FP32 的精确位模式（包括零符号的往返）。历史结果和 fixture 以受控哈希链相连；这仍不是外部可信执行证明。

原 ELF 通过预声明的 ELF64/LE/x86-64/LP64、五入口和唯一 `abort` import 检查后加载。调用签名为 `ctypes.c_uint64`，精确执行 2 次 group_begin、6 次 row_first、6 次 group_add 和 1 次 quality_decide，总计 15 次；七候选不调用 row_finish。源码没有重跑原 9,489 次数值资格。

`historical_quality.evaluate` 从实际返回 word 取 `status = word & 255`，检查高保留位、rows/classes、计数界和严格改善关系。`replay_engine.run` 仅在结构有效且 status=0 时进入 restore；status=1 或 invalid=2 均不进入该分支。已知 expected word `0000000703000000` 在恢复分支完成后才断言，因此不参与选择恢复动作。不能将非零 packed word 的真值视作通过，这份源码没有该错误。

这里的 Python 负责受控历史来源检查、RPC 运输和分支调度；HIA 原生 ELF 负责 argmax/计数/严格比较；Rust 原生工具负责写入和恢复工件。这个分工需要如实保留，不能把外层 Python harness 称为新实现的原生 MCP quality route。

## 未知效果与退出

mutation 登记和 fsync 事件发生在请求发送前；完整回执成功保存前保留 pending mutation。超时、断连或回执未能保存会留下 `UNKNOWN_PARTIAL_EFFECT`，且 `rpc` 拒绝未解决 mutation 上的后续调用。每种 mutation 最多调用一次，没有自动重试、额外候选或额外负控。

`finally` 中没有 restore，只有本次进程退出、文件身份及资源核查。正常完成必须 stdin EOF 后 exit 0；等待失败只能清理本 harness 用 `start_new_session=True` 创建的进程组，强制清理不算正常 EOF。未知 mutation 的状态不会因后续清理失败而被改写成成功。

启动前和启动后对同 config 做只读进程观察，最终 owner 互斥仍由原 Runtime 的 owner lock 决定；观察本身不是原子租约。源码不清除现有 owner、不改 roots/state/policy、不启动 HTTP 服务。资源门读取当前进程的 cgroup，要求实际 512 MiB、一个 CPU quota、无 OOM 事件及 nice 至少 10；如果部署环境不满足，应保留具体拒绝，不能改门绕过。

## 必须保留的结果解释

如果唯一后续执行通过，只能报告：固定、已知的 0/3→0/3 历史结果经原生 HIA 判定拒绝后，受控外层调用了真实 Rust restore，并完成原字节校验。它不是新的模型质量评估、收益证据、可信第三方结果导入、正式 MCP gate 或生产崩溃恢复证明。格式合法的伪造历史不能由计数核认证这一限制仍在，既有 116 臂和原生工件链的身份也没有被本包重写。
