# HIA 宽整数最小二乘：实际结果

真实 B3 HIA 编译器已经生成共享库，首次正式构建和首次正式 38-call 验收均通过。12 个候选的完整 80 bytes 输出逐字节等于独立物理单位 Fraction 推导；3 个 HOLD、23 个拒绝均零写。候选实际折叠 1,042 行，D 达到 `2^81`（需要 82 bits），分子幅值达到 90 bits。这里实际执行了超出 signed64 的原生累加、带符号抵消和精确量化。

Python 只生成静态 HIA、打包原观察、调用动态库及事后核对。HIA 自行计算 `R=Z-H-16TU`、`D=ΣT²||Z||²`、`Nλ=-65536ΣT Z·R`、`Nω=65536ΣT(JZ)·R`，并输出 box 内的 `floor(N/D+1/2)`。候选系数没有由 Python 预先算好再提交。完整 ABI、范围、128-bit limb 证明和先验证整帧后写入的控制流见 `CONTRACT.md`。

## 原始证据与范围

外部证据位于 `/workspace/scratch/1d6dbe589671/continuation_20261220/hia_temporal_identification_native/`。`native-check-v1/RESULT.json` 记录实际计数；`NATIVE_TRACE.jsonl` 保留 38 对 before/after，含 source、output、workspace 全部原字节及三个缓冲区各自左右 16 bytes 原始 canary。`VALID_CASES.jsonl`、`REJECTION_CASES.jsonl` 保存每例核对。

| 验证 | 实际结果 |
|---|---|
| 原生调用 / candidate / HOLD / reject | 38 / 12 / 3 / 23 |
| candidate 折叠行 | 1,042 |
| 最大统计量 | D 82 bits；N 幅值 90 bits |
| 负半格与正半格 | `-2.5→-2`；`2.5→3`；`100.5→101` |
| 正反序 mixed | 全统计量及候选均相等，`(64,-143)` |
| 512 行带符号抵消 | 两分子为 canonical 零，候选 `(64,0)` |
| 原生调用累计墙钟时间 | 16,463,091 ns |
| 验收脚本墙钟 / 外层进程墙钟 | 678,919,487 ns / 1.444186789 s |

计时仅描述这次功能验收，不能当吞吐基准或整个学习成本。独立 reference 的额外 ratio/primitive 探针没有计入这 38 次原生覆盖。保留 canary 字节使离线复核可以核对原记录，但不构成一般内存安全证明。

## 来源 pin

native 11 源发布提交：`b6eaed84cc8f2e04269e9d46b43052f68bccbedf`；独立 reference 7 源提交：`b228f030d383d8a1370577a00cfcfb61bdf9a8cb`。

| 工件 | SHA256 |
|---|---|
| native 外部 manifest | `9434eecae867f22ae043eff3b5829d9bd1dbc2ed58f6fe0f3140c4d98a3f12ac` |
| reference 外部 manifest | `bd6cc716cb2944c29943713eb294000dd2db7727ba6f1e7ab414ead95b377594` |
| BUILD_RESULT | `b240cfef9e8af5bcc01396734ac78e7877a9fd0f0a89845ca921fe0b5bf97a99` |
| shared library，54,056 bytes | `7e89c44cc7610a9b27398a2e395bf06cb3e80efa32be7bffc9362e2805501356` |
| 正式 RESULT | `654124b6b794d7eda7ef1e770a10b65294bbc60bea083f43059eaef9ecf371cc` |
| 原始 NATIVE_TRACE | `ecb8be5fff9a0dc5515786d5dd5e585fb8e100de8b31406e3c41fe850c8da081` |

Root 在执行前独立核对源码和构建产物。编译使用固定提交 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` 的既有 B3；编译器身份、实际加载模块来源、编译输入、原始 driver/ld 日志、目标文件和链接命令全部保留。按既有 ELF 入口，只将编译输入的模块名改为 `selfhost_elf`，16 个函数文本不变；生成源与真实编译输入各有自己的 hash。

发布前独立审阅提出 helper 在外部 pin 之前加载的顺序问题。仅修正 build/verifier 引导：stdlib 先核 manifest，再核 helper 同一字节串，之后才执行 helper。旧版本、diff 与新 pin 均保留，算法及夹具未改。重连后 Ruff 临时路径丢失的格式检查中断另记为工具事件，没有算作原生失败或重跑资格的理由。

## 本结果不能代替的验证

本算子解决已知驱动、完整状态、有界二维模型的隐式代数最小二乘。D>0 不保证信号充分、未来预测改善或隐藏状态可辨识；下一状态噪声还产生 errors-in-variables 问题。实际独立预测评价、owner 的 exact observation set 采纳事务、旧新请求与冷恢复由另一阶段验证。本资格没有采纳模型，也没有创建训练/确认质量样本。

因此，本结果不证明一般 PRED 训练、原生自动微分、七类学习细胞、自动分化优势、Rust Agentd 产品调用或 RSI。

独立代理已经只读复核原 38 次调用、全部输入/输出与 canary、零写分支和时间账本，并用独立物理单位 Fraction 重算 12 个候选的 1,042 行，全部通过；没有再加载原生库或生成新样本。相邻 `hia_temporal_identification_native_review/offline-v1/INDEPENDENT_REVIEW.json` 的 SHA256 为 `093e79d685b5270e05d422780cb7a7ae06b777e3960a23e03dcde39139803669`，`FRACTION_REVIEW.json` 为 `02018a8d849f980cc24a849778226d432abaec33ffa60605caf3066c9521f8ae`；同目录上层保存独立复核代码和源码审阅。
