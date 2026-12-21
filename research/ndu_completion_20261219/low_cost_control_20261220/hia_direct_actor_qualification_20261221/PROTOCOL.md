# 独立 HIA direct-codegen 整数核资格协议

## 1. 冻结目标与边界

本协议只检查一个合成的 96×3 有号整数 dot+b 核，以及该核采用的借用字节 ABI 和 checked i64 算术。尚未执行。候选经审阅、四源身份冻结并先发布 Git 后，才允许唯一正式运行；首个非预期失败保留原件并停止，不修改源重跑。本资格不读取模型权重、训练集、validation 或 test，也不证明真实 actor 的量化误差、动作一致、NDU 收益或性能收益。

编译来源固定为 `TrillionniumFoundation/Hepta@a2bc7dd6d479ca667098b83bc4c9fcce87e92580` 的全新干净隔离 Git checkout。采用 Python 托管的 `hepta.hia_core_api.build_core(..., backend="native")`，其 emitter 直接产生 x86-64 指令；shared 阶段由 GNU ld 链接生成的 object。称为 **hosted direct backend**，不称为自举编译。既有 MCP describe 的 failed 127 身份不变，不改 MCP 配置、slot、已安装编译器或选择清单。

已只读核对的入口是 [build_core](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_core_api.py)、[native emitter/linker](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_program_native.py)、[borrowed-byte ABI](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_native_byte_abi.py) 和 [项目依赖](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/pyproject.toml)。普通 `hia build --backend native` CLI 只接受 object，不能替代本协议显式 borrowed/shared API；项目必须依赖为空，Python 至少 3.11。这里不启用可选求解器或优化器。

## 2. 合成域与 ABI

输入是 96 个 little-endian 有号 i64，逐元素范围 `[-32768,32767]`。常量 `w[j,i]=((i+1)(j+3)17 mod 127)-63`，bias 为 `(23,-47,89)`，输出三个 little-endian i64。每行的绝对界为 `abs(bias[j])+sum(abs(w[j,i])*32768)`，覆盖每个部分累积并小于 i64 上界；程序仍保留每次乘法和加法的 checked guard。该域与以后真实模型的量化尺度/输入域独立。

Core 使用 v9、导出 `ndu_dot96x3`：`readbuf` 输入 768B、`mutbuf` 输出 24B、Core 返回单个 u32；显式借用导出清单是 `(("ndu_dot96x3",768),)`。外部原型为 `u64 fn(pointer,u64,pointer,u64)`。返回高 32 位为 ABI 状态，低 32 位为 Core 状态。ABI 状态 1/2/3/4 对应 extent/null/address-wrap/mutable-alias；Core 状态 10/11/12 对应输入长度、输出长度、合成域拒绝。所有长度和域检查在输出写入前完成；三行算术完成后才写输出。

包装器的 768B 上限同时作用于两个传入范围，核内另要求精确 768B/24B。调用方须提供存活且真实足长的分配；数值检查不能证明指针来源。负案例仅采用真实自有分配、显式 null、或同一分配中可定位的重叠范围；不构造任意非空伪地址。本次不执行 address-wrap 状态 3 的探针，不把未检查的入口范围称为已覆盖。

另导出 `ndu_i64_probe(i64 a,i64 b,i64 c)->i64`，执行 checked `a*b+c`，用于边界和溢出终止检查。溢出语义是 abort，不是可恢复状态码；不得据此宣称真实模型可以在原进程捕获 trap 后 fallback。原 unsigned score selector 的证明不转用于此新整数/缓冲区核。

## 3. 固定资格范围

| 检查 | 冻结数量 | 预期 |
| --- | ---: | --- |
| 合法向量：8 个全局图样、96×4 个基向量、3×2 个行极值 | 398 | 三个输出逐字节等于独立 Python 任意精度 dot+b |
| 同一自有分配中首尾相邻的两个合法范围 | 1 | 成功，输入和输出外的字节不变 |
| 输入长度 0/760/767；输出长度 0/8/16/23/25 | 8 | Core 10 或 11，所有字节不变 |
| 两个超 extent、两个 null、两个自有范围重叠 | 6 | ABI 1/2/4，所有字节不变 |
| 位置 0/47/95 上各放 LOW−1/HIGH+1/i64-min/i64-max | 12 | Core 12，所有字节不变 |
| 标量零、负值、min/max、可表示乘积/加法 | 8 | 精确任意精度参照相等 |
| 两个乘法溢出、两个加法溢出 | 4 | 独立子进程 `SIGABRT`，不是零退出 |

合计 **425 次借用 ABI 调用（399 成功、26 拒绝）和 12 次标量调用，即 437 次 native 调用**。一个子进程完成 byte 案例，另外 12 个新子进程各执行一个标量探针，共 13 个 worker。每个 worker 限制 CPU 10 秒、地址空间 256MiB、core dump 0，父进程 deadline 20 秒。预先声明的 4 次 SIGABRT 是负对照成功条件；其他信号、超时、状态或字节差异均使资格失败。

一次资格包含明确的两次 emission/build：先 object，再 shared，保留两份收据和原 `.o/.so`；两者 object SHA 必须相同。不得将第二次 build 写成失败重试。Core、source、linker、产物身份均前后核对，导出集合必须恰好含上述两个名称。全部有限检查只支持本固定核、工具链与已检查输入；不构成后端普遍 refinement 或全语言 soundness 证明。

## 4. 固定环境与唯一执行

执行器固定 Linux x86-64 little-endian LP64、CPython 3.12.16、GNU ld 2.44；ld 实际路径 `/usr/bin/x86_64-linux-gnu-ld.bfd`，SHA256 `d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b`。Python executable、版本、字节身份写入原件。若存在任何 `HEPTA_HIA_` 环境选择变量则拒绝，保留环境而不静默清除或改选；不引入已选 helper。

`SOURCE_FREEZE.json` 只列 `kernel_spec.py/native_worker.py/run_qualification.py/PROTOCOL.md` 四源的 bytes/SHA；外层及脚本对这四源与 freeze 五文件做前后身份核验。Hepta checkout 核对固定 HEAD、tree、clean status 和六份关键源码 SHA；使用 `python -B` 和 `sys.dont_write_bytecode`，不在 checkout 写 pyc。输出须为 checkout 外的新任务目录，已存在则拒绝。

预定唯一命令如下；实际绝对路径、UTC、stdout、stderr、退出码与 elapsed 由外层收据完整保存。外层总预算 180 秒，不能把 timeout 当通过。公开 API 的 native 路由没有 `timeout_seconds` 参数，因此不传入伪造选项；其内部 linker 自带有界子命令，外层仍负责完整执行预算。

```sh
python -B run_qualification.py --hepta-source <fresh-clean-a2bc7-checkout> --output <new-output-directory> --linker /usr/bin/x86_64-linux-gnu-ld.bfd
```

保存五个输入副本、`START.json/RESULT.json`、Core JSON、两份 build 收据/command log/elapsed、`.o/.so`、425 行完整案例（包括源/目标原字节）、13 组 worker stdout/stderr/退出收据。失败时已经形成的原件全部保留；不中断身份历史来改写结果。build 收据的 `native_execution_qualified=false` 保持原文，后续有限调用结果另记；不修改上游资格声明。
