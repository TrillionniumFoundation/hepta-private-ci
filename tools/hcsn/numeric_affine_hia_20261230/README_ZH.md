# HCSN numeric affine：HIA 原生算术资格

## 已完成的行为

`affine_q24.hepta` 经固定 Hepta 编译器直接生成 x86-64 ELF，实际执行了偏置初始化、一次乘加、最终最近偶数舍入三个导出。170,482 次成功原生调用中，134 个 32×32 投影共有 4,288 个输出，与 Python 无界整数参考逐项相等；12 个非法 ABI 输入在独立子进程中实际触发 SIGABRT。

本实现对应 Rust `HcsnQ24Affine32V1` 的受限整数语义。数学义务见 [MATHEMATICS_ZH.md](MATHEMATICS_ZH.md)，执行条件见 [PROTOCOL.json](PROTOCOL.json)，实际结果见 [qualification/RESULT.json](qualification/RESULT.json)。

## 接口与合法域

| 导出 | 输入 | 输出与验证 |
| --- | --- | --- |
| `q24_affine_bias` | 二补数偏置 b | 验证 abs(b)≤2²⁴，返回精确 b·2²⁴ |
| `q24_affine_mac` | 分子 A、权重 w、输入 x | 验证 abs(A)≤2⁴⁸，abs(w)、abs(x)≤2²⁴；精确乘加后再次验证分子范围 |
| `q24_affine_round` | 分子 A | 验证 abs(A)≤2⁴⁸，除以 2²⁴并按最近偶数舍入 |

每行完整参数接纳条件是 abs(b)+Σabs(w_j)≤2²⁴。它推出任意合法输入 abs(x_j)≤2²⁴ 下，所有中间分子的绝对值均不超过 2⁴⁸。宿主仍负责整行参数检查；primitive 局部 guard 不替代完整行接纳。

u64 传递有符号二补数位模式；受限域内 wrap 乘加的有符号解释精确。偏置先计入分子，整行只在结尾舍入一次，保留半整数处的正确奇偶性。

## 实际资格结果

| 项目 | 实测 |
| --- | ---: |
| 成功原生调用 | 170,482 |
| bias / mac / round | 4,297 / 149,813 / 16,372 |
| 保留的 primitive 案例 | 24,690 |
| 边界 MAC 案例 | 597 |
| 随机合法 MAC / 随机舍入 | 各 12,000 |
| 矩阵 / 输出 | 134 / 4,288 |
| 最大整数误差 | 0 |
| 非法输入子进程 | 12/12 返回 −6（SIGABRT） |
| 编译 wall | 0.084581458 秒 |
| 资格 wall | 14.021980824 秒 |
| 资格父进程 CPU | 0.590104096 秒 |
| 父进程峰值 RSS | 51,996 KiB |
| 科学任务模型 forward | 0 |

父进程 CPU 不包含拒绝子进程的 CPU，不能写成总 CPU。上述数据是算术切片的资格成本，不是完整 HCSN/Cell 请求的延迟或吞吐。

固定编译器提交 `62649f3b05e84ef1309837de52958ca6df8fb923`，Git tree `189b18b3532ac745743e4deed2d560ec10250f27`；执行前后工作树 clean、源 SHA 不变。ELF 15,392 bytes，SHA256 `8d45da02447fe22facf51362925e935681124df39202ff7faef0a388ae4823e2`。

## 构建恢复与原始证据

第一次构建因稀疏 checkout 缺少 `docs/HIA_CORE_LOWERING_ABI.json` 失败，尚未执行原生调用。随后完整 docs 获取在 120 秒超时。最终只补齐同一固定提交中的四份 ABI JSON，逐 Git blob 核对；编译器代码与验证条件未修改。第二次资格运行成功。

[qualification/EXECUTION_RECEIPTS.json](qualification/EXECUTION_RECEIPTS.json) 保留首次失败、获取超时及成功执行的终态与 stdout/stderr。[NATIVE_EVIDENCE.zip](NATIVE_EVIDENCE.zip) 保存完整源冻结、Core、backend、build、ELF、24,690 个案例及 134 个矩阵的详细证据。ZIP SHA256：`eecda241d7983b990465617ffc8335fc4c6fe8fc63206a6e7678c88228f5e95d`。

复现时准备上述固定提交的完整 Hepta checkout，包含 `hepta/` 与 ABI 文档，执行：

```bash
python3 qualify.py --compiler /absolute/path/to/pinned/Hepta --output /absolute/path/to/new/output
```

使用独立输出目录，保留源冻结及失败记录，不覆盖已有结果。

## 系统边界与下一步

当前 provider 使用已验证的 Rust Q24 投影实现。此 ELF 尚未被生产 provider 或 Cell owner 加载；参数数组、矩阵/行循环、整行 L1 接纳和 ABI 传输仍由 Python 资格宿主完成。编译宿主是固定 Python HIA compiler。

下一步需让受同一 admission、身份和资源约束保护的执行路径调用原生对象，把行循环、缓冲区 ABI、完整请求成本和恢复行为纳入验证。当前结果不构成完整 HCSN 原生化、自举编译器、任意输入的后端 refinement 或 RSI 收益证明。
