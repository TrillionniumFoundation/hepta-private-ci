# Q24 状态风险核：HIA 直接机器码资格

日期：2026-12-22。此阶段把已经冻结的 `state_risk_v1/belief_kernel.py` 整数表达式实现为实际 HIA Core，并通过 Hepta 的直接 x86-64 后端执行。Stage 1 的原始结果保持不变；该阶段新增真实 native 证据。

## 实际构建与调用

编译器来自 `TrillionniumFoundation/Hepta` 固定提交 `1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa`。源码未修改。`build_core.py` 直接生成 `hepta.hia.program.v8` 的显式整数操作；`verify_program` admission 之后，`build_program_machine` 直接产生机器码和 ELF 对象，GNU ld 完成共享库链接。此次构建没有使用 LLVM、C/Rust 代码生成、外部汇编器或失败回退。后端自身是现有 Python 实现，不能据此称为 HIA 自举。

八个标量导出分别实现有效概率、first/latest 一阶和二阶矩、单槽损失、总风险和稳定 H/W/R 并列选择。所有数值是 i64 ABI；乘除与加减使用 checked HIA 操作，除法向零舍入，输入范围不符走显式 bounds trap。其数值含义仍依赖 Stage 1 声明的联合条件独立性和合法目标矩，ABI 范围检查不替代统计模型假设。

| 项目 | 观测结果 |
|---|---:|
| 正常原生函数调用 | 262,148 |
| 预期越界中止子进程 | 10，均为 SIGABRT |
| 资格序列 | 32 × 512 = 16,384 个事件 |
| 精确一致的矩分量 | 98,304 |
| 精确一致的动作风险 | 49,152 |
| 精确一致的动作 | 16,384 |
| 并列选择案例 | 4，H/W/R 顺序一致 |
| 资格 wall / 主进程 CPU | 3.623863052 秒 / 1.604003932 秒 |
| 最大 RSS | 35,932 KiB |
| 新拟合 / 正式 E | 0 / 0 |

CPU 数字不包含越界子进程的累计 CPU。40,281 是所选动作对应的**投影 MEM 原语调用**，本阶段没有执行这些 MEM 原语，也没有把风险核装入生产 owner。正常 native 计数来自实际 ctypes 调用；guard 子进程另计，没有把它们重复计入 262,148。

这批输入使用固定实现资格种子 970023，与已有 Q24 资格对应，永久属于开发验证，不能再充作新 E。风险值和动作的精确一致性是有限功能资格，不是所有 signed-native 输入的后端 refinement 证明。Stage 1 中 3 个风险间隔不足的数值不确定决策仍保留；本次整数对齐不会消除它们。

## 固定身份

| 对象 | SHA-256 |
|---|---|
| 原始 Core JSON 字节 | `bc475af1f93e5673fbfe11f41936d769f274eadda7ab7da909b07a5d6284fb1d` |
| admission 后 canonical Core | `92f08f7873ec647fbebc45a844102e8ef31a2e905c32bc4e18e21a2744a2fa2b` |
| 实际共享库 | `906637caff45d556ceaa602f5b3b6497d4470c9af15216eaa266e2465b83dd57` |
| 实际 native 原始数组 | `610e32702fe3d401a47ffa20e339b109f8861b2b35168fcd2b909e5d76ebd51e` |
| 固定整数参考 | `9c6da4abf7b4c99a2374e79a89b68313e7816bf9d9a47077053d91298a1b6444` |

`native_build_v1/BUILD_RESULT.json` 保存真实命令、linker 身份、38 个实际载入编译器模块的 SHA-256、对象和机器码段的哈希及 ABI 检查结果。编译器自身的构建回执在构建阶段写为 `native_emitted_not_executed`；后续执行资格在单独的 `native_qualification_v1/RESULT.json` 中。没有反向改写构建阶段的历史。构建 helper 的临时对象文件已按其原流程清理，保留其哈希，不声称保留了该临时文件的原始字节。

先前 Pocket4 输入安装任务 `1a2a067458c-d253-df1a` 已确认完成；独立 admission 请求 `1a2a0683c7f-d253-df3b` 在读取超时后仍为未知结果，未重新提交。这里记录的实际机器码构建和调用发生于当前 Linux x86-64 工作区，来源提交和任务身份与该远端请求分别记录。

## 从固定源码重建

在新目录运行，避免覆盖保留的原始回执。把本目录的 `build_core.py`、`state_risk_q24.core.json`、`compile_native.py` 和 `qualify_native.py` 复制到该目录，并把 Stage 1 的原始 `belief_kernel.py` 作为整数参考。取得固定 Hepta 源码为该新目录下的 `compiler/`，检出上述提交，使用 Python 3.12、NumPy 2.3.5 及可用的 GNU ld：

```bash
git clone --no-checkout https://github.com/TrillionniumFoundation/Hepta.git compiler
git -C compiler checkout 1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa
python3 compile_native.py
python3 qualify_native.py --library native_build_v1/state_risk.so --symbols native_build_v1/SYMBOLS.json --reference belief_kernel.py --core state_risk_q24.core.json --output native_qualification_rerun
```

`compile_native.py` 是此次实际执行的构建脚本，保留原历史请求字段。重跑会产生新的命令、环境与时间，不能覆盖原测量。源码和 linker 身份不同可能改变二进制字节；应重新保留这些身份，而不是强行复用原结果。正式接入 owner 仍须补齐确定性的原生调用边界、运行身份与完整状态提交/恢复证据。
