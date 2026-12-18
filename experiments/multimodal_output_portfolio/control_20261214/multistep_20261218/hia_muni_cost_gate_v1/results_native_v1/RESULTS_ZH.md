# HIA 动态 NFE 成本门：实际 native / VM / 独立参考验收

冻结源 `19b08df6d48487ed2329d9c6eab7b0596932af30` 已于 2026-12-18 10:42:19–10:46:19 UTC 执行一次，正常退出 0，完整 6,785 例三方一致，零不一致。没有重试、模型调用或 GPU 分配。`RUN_FREEZE.json` 和 `PREPARATION.json` 保留执行前事实；本目录另外提供执行后的证据。

## 实际运行与结果

源码核对覆盖固定 `e38e998b0a7c3cccc546a2867706134036081ccd` 的 251 个文件，在导入 HIA 前和全部比较后各核一次。10 份冻结文件与发布 commit 的字节一致；Core 由冻结 maker 重新生成后字节相同。实际程序为 1 函数、7 个标量参数、1 个 block、100 条 Core op。

官方 direct-machine-code 路线生成 ELF object/shared library；通过 `ctypes` 实际加载并调用共享库，包含第 7 个参数走 x86_64 栈的情况。每例分别执行独立 Python 自然整数参考、原生函数和官方 VM，三方完成次数均为 6,785。没有 Rust/C/LLVM 编译或 fallback。每例 VM 都正常返回、使用 102 ticks，全部已记录 VM 资源计数为零。

| 实际输入组 | 例数 |
| --- | ---: |
| 合法物理预算边界 | 3,648 |
| 可行掩码的 ternary 分数 | 729 |
| 可行掩码的有符号极值分数 | 144 |
| 严格分数排列 | 216 |
| 非法 prefix domain | 1,024 |
| SHA256 确定的全宽分数 | 1,024 |
| 合计 | 6,785 |

实际返回 FINISH / ADVANCE_TO_1 / ADVANCE_TO_7 / ADVANCE_TO_25_AND_DELIVER 的次数依次为 1,849 / 257 / 411 / 137；4,131 例返回 INVALID。输入语料 SHA256 为 `ea898ae5f36304b6f1bad3af9316fcdf0b46e9db3b98f5e3ed38862794ebc403`。完整逐例记录保留每个 7 参数输入、三方结果、VM 状态、程序 hash、ticks 与资源计数。

## 成本与 horizon 语义

`budget` 是继承 prefix 已支出 `2k` 之后的剩余 batch NFE；不能重复扣除 prefix。合法 prefix 仅为 `k∈{0,1,7,25}`，合法预算满足 `0≤B≤50−2k`。`horizon` 计算剩余控制决策次数，包含终止决策，不表示模型步或 NFE。`H=0` 拒绝。

FINISH 在 `k<25` 时费用 2、在 `k=25` 时费用 0；到 1 或 7 的 advance 需要预留后续 FINISH 的 2 NFE 和一个控制决策；到 25 的 advance 已交付端点，本身就是终止动作，无额外 FINISH。选择器仅在可行 action 中按有符号整数 score 取最大值，严格大于比较保持最先 action 的平局规则；显式 seen-valid 状态避免 `I32_MIN` 与非法掩码相等造成错误选择。

这次结果补上此语义对应的真实 7 参数 native / VM / 独立参考有限语料验收。全域算术论证见既有 `PROOF_ZH.md`；该论证与有限测试均不等于 native 后端的全域形式化精化证明。

## 外部监督与实际资源

外层 GNU `timeout` 为 600 秒，TERM 后允许 10 秒强制终止宽限；`prlimit` 实际设置并由运行进程读取确认 `RLIMIT_AS=(1073741824,1073741824)`、`RLIMIT_CPU=(600,600)`。没有可用 aggregate cgroup 接口，因此这里的 1 GiB 是每进程虚拟地址空间硬限，子进程继承；不能描述成整棵进程树的 aggregate RSS 限额。

主程序记录 wall 239.091536226 秒、主进程 CPU 182.562791891 秒、子进程 CPU 0.870429 秒、主进程 peak RSS 23,130,112 B；包含限额探针和解释器启动的外层 wall 为 239.341650211 秒。这些是当前单次执行事实，非性能基线或加速比。完整 stdout 510 B、stderr 0 B，终止回执没有超时。

## 原始产物与保存后复核

`ORIGINAL_ARTIFACTS.zip` 原样保存 13 个实际文件：请求、实际限额、退出回执、完整 stdout/stderr、RESULTS、构建回执、规范 Core、逐例 gzip、object/shared ELF 及其 hex 副本。`ARTIFACTS_MANIFEST.json` 为每个原件提供字节数与 SHA256。

`audit_saved_artifacts.py` 只读取已保存文件，没有再次导入 HIA、模型或参考函数。它重新核对完整逐例记录的编码、序号、7 参数类型和 ABI 边界、输入语料 hash、三方已存结果、VM 状态/资源、全部汇总计数、Core/object/shared hash、hex 字节、构建回执、外层退出与日志 hash；打包后逐成员核原字节和 CRC。实际结果见 `POSTHOC_AUDIT.json`：13 原件、6,785 记录均通过，输入未变化。它是保存与汇总一致性检查，不是新的科学复现。

## 结论边界

已实际验证的组件是整数动态成本、终止 reserve、可行性与 argmax 门。分数由冻结测试输入提供，不是运行 NDU 或训练出的 Q 值。这次没有原生 MLP、真实生成器接入、模型调用、浮点分数量化、跨别名全局状态所有权证明，也没有建立端到端性能收益或全局最优性。下一步须把该门接到具有真实预算和状态所有权的控制器，并分别验证 NDU 估计、动作执行与质量指标。
