# HIA Q24 phase 的研究本地持久状态

本目录把仓库已有的真实 `HIAQ24Phase.step_words()` 接入显式版本状态、不可覆盖的检查点、独立进程恢复和分叉重放。数值前向仍由原来的 HIA Core v9 生成的 ELF 完成。新代码没有场计算器、隐式方程求解器、训练模型或 Python 数值后备路径。

它关闭的是**有界单 phase 的本地持久执行接入**。名称中的 `native_stem` 是开发工作目录；这里没有声称完整 0.1B/0.5B/1B stem、七种 role head、参数存储、训练或生产 owner 已经原生化。

## 为什么需要这个接入

在基线 `c39d5c4022d39977373ea16ccf35cc6c37a7f375` 中：

| 现有组件 | 已有能力 | 与本接入的边界 |
| --- | --- | --- |
| `foundation_20261227/hia_phase_operator.py` | 固定 ELF/profile/table 身份；真实 Q24 x/v/b 前向；域检查；8 字输出检查 | 调用者自己持有状态；没有会话、检查点或恢复接口 |
| `direct_stem_20261227/session_state_v1.py` | 带模型/head/profile 身份的本地持久张量 | 保存 float32 `b`/`ready`，要求 Torch 数值 profile，与 Q24 x/v/b 不是同一模型或 ABI |
| `editing_continuation_20261228/session.py` / `session_v2.py` | Torch direct-stem 的本地编辑会话、恢复与回放 | 使用 `load_direct_stem` / `forward_checked`，不是 `phase_step` 消费者 |
| `editing_continuation_20261228/native_bridge/produce.py` | 把 Torch 会话结果接入原生事件桥 | 事件桥不等于 HIA phase 数值前向 |

对已物化的 `tools/hcsn`、`codex-rs/hepta-neuron` 和 `codex-rs/hepta-runtime` 源码检索，原 `HIAQ24Phase` 的直接消费者只有原资格测试。这个结果没有把新的本地会话注册到生产 `CellStateOwner`。

## 原数值契约保持

原函数是 `phase_step(table: readbuf, state: mutbuf, drive: i64, target: i64) -> u32`。Python 继续通过原 wrapper 的 borrowed pointer/length ABI 调用；非零 packed status 拒绝。

| 内容 | 契约 |
| --- | --- |
| 进入状态 | 三个精确整数 Q24 words：x、v、b |
| 原生输出 | 八个 signed i64 words：x、v、b、x-b、Call、Risk、table 方程残差、迭代次数 |
| 状态范围 | x/v 在 `[-32,32]`；b 和 target 的整数区间为 `[-14163040,-4687381]` |
| 控制 | drive 的整数范围为 `[-8*2**24,8*2**24]`；target 是物理边界，不能传 logit |
| 域检查 | 原 wrapper 的 `abs(x)+ceil(abs(v)/8)+ceil(abs(drive)/8)+2**24 <= 32*2**24` |
| 算法 | 原真实 Call/Risk table、边界松弛、32 次隐式二分、recovery 更新 |
| 平台 | 保留的 ELF 仅适用于 Linux x86-64 和兼容 libc |

原 ELF SHA-256 为 `1218de9c90d6e77f49bb8271bd7d6b370ef2e3038f46e2d748a73dbaacc4d3fa`，profile 为 `d1809a451326276bef1f91b75a134ed26a7a860e934543219a9e098a8b358855`，table 为 `ef4f7e4a9d3cd05b1b54a055e498e2afecfbb50ee337133f9a81098e8f3a9541`。新驱动还固定原 wrapper 源码身份，并把自身源码身份写入检查点。原 Core、ELF、profile、table、证明回执和物理比较证据均未修改。

原 `core_admission` 和 `encoding_check` 不能替代全输入的独立 native refinement。原有 signed arithmetic、borrowed buffers、load/store 和循环的独立机器语义证明仍缺失。因此本目录所有回执继续明确 `independent_native_refinement_proved=false`，没有请求 adopt、rollback 或更改 runtime slot。

## 状态与失败语义

`NativeSession` 保存 schema 版本、kernel/source binding、session/branch 标识、分叉代次、下一个事件游标、三个整数状态字及最后完整八字输出。没有 float 转换，也没有 pickle 或 NumPy 反序列化。

`advance(controls, expected_next_event_index=...)` 在会话锁下检查游标，先验证整批控制的整数类型和静态数值域，再用复制的状态逐次调用原 native wrapper。只有所有返回通过检查，才一次性提交最终状态。中途 Python 异常会丢弃已经算出的批次前缀；原生工作计数仍包含已经返回的调用。

已加载的 table 在第一个 FFI 前、每次 wrapper 调用结束后及检查点发布前核验身份；出现变化就永久关闭该本地会话。该检查解决本地故障检测顺序，不构成对不可信进程内代码的安全隔离。

原 native checked trap 仍会终止进程。驱动没有把 abort 伪装为可捕获的异常，也没有在失败时输出旧数值作为新结果。最后成功发布的检查点是进程恢复边界。新的逐批内存提交和持久文件发布并不构成整个工作流的事务日志。

`checkpoint()` 完整序列化后写同目录临时文件，检查写入长度，flush/fsync，使用 `os.link` 发布新路径，删除临时文件并 fsync 目录。已有目标被拒绝；不会覆盖旧检查点。CLI 输出目录必须有已存在的父目录，创建后也同步父目录；完成回执最后发布。

`restore()` 必须收到调用方另持的引用：checkpoint SHA-256、session、branch、generation 和游标。读取仅允许大小受限、非末级符号链接、单链接的普通文件；拒绝重复 JSON key、非规范编码、额外字段、布尔整数、越界状态、坏输出及身份不匹配。校验成功后才加载 native phase。这个 SHA 是内容身份，不是签名或授权；调用方和进程本身仍属于受信任执行环境。

`fork()` 从指定检查点产生独立本地对象，保留状态和事件游标，使用新的 branch 标识、增加 generation，并记录原检查点引用。它不会修改原对象或原文件，也没有跨进程唯一 branch 注册、writer fencing 或生产回滚权限。旧源码绑定的检查点不能被新源码悄悄接管；升级迁移需另做显式资格验证。

## 使用

在仓库根目录运行，目标检查点路径必须尚不存在：

```python
from pathlib import Path
from tools.hcsn.native_stem_20261229.state import NativeSession

path = Path("/tmp/hia-phase-example.json")
with NativeSession(session_id="example", branch_id="main") as session:
    boundary = session.inspect()["state_words"][2]
    outputs = session.advance([[0, boundary]], expected_next_event_index=0)
    reference = session.checkpoint(path, expected_next_event_index=1)

with NativeSession.restore(path, expected=reference) as resumed:
    next_outputs = resumed.advance([[0, boundary]], expected_next_event_index=1)
```

CLI 使用 `hepta.hcsn.hia-phase.local-command.v1` 请求。`operation=new` 需要 session/branch、`initial_words`（可为 null 使用原中点初始值）及 controls；`resume` 需要 checkpoint 路径、调用方持有的 reference 和 controls；`fork` 另需要新 branch。每批最多 4,096 次前向。

```sh
python3 -B -m unittest tools.hcsn.native_stem_20261229.test_state -v
python3 -B -m tools.hcsn.native_stem_20261229.qualify \
  --output /tmp/hia-phase-state-requalification
python3 -B -m tools.hcsn.native_stem_20261229.cli \
  --request /tmp/hia-phase-request.json --output /tmp/hia-phase-run
```

数值执行和本目录测试只需要 Python 标准库及仓库原 artifact。新证据保存在 `research/cell_system_review_20261229/native_stem_integration/`：完整输入、完整八字输出、检查点、各 worker 回执、source manifest 和成本。记录中的绝对路径是当次执行的来源信息；上面的重新资格命令会为新的输出目录生成新请求。

## 实际结果与其限制

最终版本通过 12 项测试，0 failures/errors/skips，测试框架时间 0.956 秒。覆盖完整恢复、身份和类型拒绝、旧文件保护、中途错误保留状态、坏 table 在 FFI 前拒绝、第一步后 table 变化时停止批次、独立子进程 `SIGKILL` 后恢复及真实 `RLIMIT_FSIZE=128` 写失败。受限写子进程得到 `EFBIG=27`，最终路径不存在且临时文件已清理。另一个 agent 独立复核了最初 8 项测试，并在修复后重跑了 2 项 table 故障回归。

本次最终版本的 26 个独立 worker 真实执行 4,499 次 phase 调用。零控制、boundary sweep、离散切换分别运行 256 events，固定种子的随机场景运行 512 events。每条完整轨迹在第 1、73、192 个事件后结束 worker，再由新进程恢复；所有八字输出逐步相等，最终完整 checkpoint 字节也与不中断执行相等。

四个相同控制分叉都与原轨迹后缀相等。随机场景另建立改变控制的分支，它与独立从原始状态完整执行“原前缀 + 新后缀”的输出相等，同时与原分支输出不同。所有祖先检查点字节保持原样。

`RESULT.json` 记录当次 worker 墙钟总和（包括进程启动和终端回执 fsync）15.447127 秒、子进程 CPU 总和 11.551130 秒。各阶段时间见 `RUNS.json` 与 worker 回执；这只是本机执行成本，没有速度提升、GPU 或 Colab/Kaggle 性能结论。未分配云资源；货币成本不可从本地环境获取，因此为 null。

这些比较证明的是有限轨迹的持久接入一致性。它们不是新的物理正确性比较，也不是统一连续域误差界、无限时稳定性、完整模型原生化或 RSI 增益证明。原物理参考比较继续以 `research/hcsn_foundation_20261227/hia_phase/` 的 1,792 次原有 native 调用证据为准。

后续生产接入仍需适配受权的 Cell state owner、真实事件/参数 ABI、各角色 head、模型版本迁移及错误隔离，并在原有 gate 内取得对应证明与采用资格。本地 session 的检查点引用不能替代这些契约。
