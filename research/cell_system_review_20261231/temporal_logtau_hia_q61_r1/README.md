# Temporal Q61 log-τ 原生响应 R1

## 本轮已完成

HIA version 4 的双滤波响应在 Linux x86_64 上完成原生构建和实际验证。执行 ID 为 `cell-rsi-d053-logtau-q61-r1-local-002`。该构件为后续有限 τ 编辑提供有误差界的响应，保留现有 Temporal Q61 状态算法。

| 项目 | 本轮原始结果 |
|---|---|
| HIA 源码 | 14 函数，397 行，20,168 字节 |
| HIA 源码 SHA256 | `a91fc1dbac9e1494430e27bb4350d1cf1402af201cc717bf0a2a38858e64b814` |
| 固定编译器提交 | `TrillionniumFoundation/Hepta@dc7c2d68440cc030426054e19665b6f20a85290a` |
| B1/B2/B3 | 新执行的三代输出均与锁定的 `515c3846…aa3a` 字节一致 |
| 原生机器码 | 15,181 字节，SHA256 `a6be9c260c9c8613faea3a48d98b2d6ace55418286d50b8b0011b12f7f66b1ae` |
| 主验证调用 | 4,697 次：4,671 成功，26 正确拒绝 |
| 原始独立进程观察器 | 另 10 次物理调用，通过 |
| 完整主调用记录 | 1,347,505 字节，SHA256 `69bbf8ef4cff5df36b1f85d2790cce1048f51f64146953beb1de4ac367fb983f` |
| 本轮总执行时间 | 16.260054967 秒；包括构建、主验证和独立观察器 |
| 主 FFI 调用累计 wall / process CPU | 71,724,882 / 74,941,483 ns，包含测量开销 |

主面板含 30 个精确 seed、2,940 个联合边界组合、1,024 个固定种子 ABI 比较和 672 个完整历史前缀。前缀来自 7 种合成输入、4 个 τ、每条 24 个事件。每次主成功调用都比较完整 152 字节返回值；另外覆盖量化平台和 version 3/4 舍入差异。拒绝面板含 23 个无效请求、2 个输出容量不足及 1 个输入验证优先级检查。不同统计存在包含关系，不相加声称独立任务数。

独立数学检查器在此前一次实际执行中检查了 70,464 个小整数单步组合、20,655 个真实尺度边界组合、2,162 次商余比较、576 次历史转移和 612 个完整乘积 shadow 前缀。该执行耗时 405 ms，独立保存；没有把它算作新增原生调用。

## 保留的失败与恢复

`cell-rsi-d053-logtau-q61-r1-local-001` 首轮构建失败：本地旧 compiler_source 缺失 181/257 个固定导出文件，首先在 `hepta/__init__.py` 报错。这轮未运行 HIA 编译或原生 kernel。

随后从原始输入包恢复 257 个文件到隔离目录，共 4,764,009 字节；逐文件核验长度、SHA256 和 Git blob。原包 SHA256 为 `b5f571f36859882c388b9818a2da93bfa3684025bf50c2b1663ddb68738dfa48`。未修改固定编译器、未覆盖旧执行目录，修复后采用新的 local-002 身份。两轮结果、恢复回执和日志均随证据包保留。

## 文件和复现

- `kernel/temporal_logtau_q61.hepta`：正式候选 HIA 源码。
- `ABI_AND_PROOF_ZH.md`：算法、ABI、数域和严格误差界。
- `runner/`：固定工具链构建、带保护区原生调用、独立整数/乘积 oracle、原始观察器和一次性执行器。
- `reference/`：257 个固定源文件的导出清单与原工具链锁。
- `independent/`：独立数学审查、BigInt 检查器、原始结果和校验清单。
- `evidence/`：两轮原始 JSON、调用记录与构建产物的完整捕获包及逐文件清单。

先按 `reference/COMPILER_SOURCE_EXPORT.json` 从指定 Git 提交取得完全相同的文件，逐文件检查 SHA256/Git blob；这只是编译所需的部分源导出，不声明完整仓库 checkout。Linux x86_64、Python 标准库、可用 GNU ld/gcc 是构建环境要求。在新目录使用新执行 ID：

```sh
python3 -I -S -B runner/execute_all.py \
  --compiler-root /absolute/path/to/pinned/compiler_source \
  --execution-id a-new-explicit-execution-id \
  --execution-site 'actual machine and environment' \
  --output /absolute/path/to/new-execution-directory
```

执行器拒绝覆盖旧目录；构建、主验证、观察器分别有 180/60/60 秒上限。新结果不能替换本轮原始证据或并入原计数。独立数学检查器的运行说明见其 README。

## 进入细胞系统的剩余条件

1. 在原 Cell/Checkpoint owner 中增加明确 version 4 状态和完整历史绑定；τ 编辑后重新建立对应状态，不能把跨版本或跨 τ 的旧状态当作新候选起点。
2. 将 response 用于有限编辑时加入响应误差及原 Taylor 余项，再由独立选择和真实下一任务检验收益。
3. 为 decision、commit validation、cold recovery 和 candidate probe 分别保留 LocalAttempt 实际成本；本轮 ns 记录尚未形成生产 owner 的 NDU 成本回执。
4. 将原始 TaskOwnerPublication 与实际 native outcome、独立 NextUse 观察、被采用的 Cell 输入连接起来，完成冷恢复和重试拒绝验证。

本轮新增模型调用、独立用户任务、生产 owner 采用均为 0。原生数值正确性已完成本节所列资格，端到端净收益与递归改进仍由后续原始任务证据判定。Colab 原 launch 仍按未观察到的历史状态保留，Kaggle 鉴权阻塞未被绕过；这里是不同身份的有界 CPU 数值验证。
