# X85 实际输入恢复与隐藏层核验准备

## 已完成的事实

已在原有 2288 个固定状态的原顺序上重建 public43，再与逐字保存的 mass33、bank9 拼接成实际 BP4 输入 X85。2288 个 public43 调用全部完成；96096 个 mass/bank F64 字保持不变。新 represent、隐藏层、输出头、Actor、DP、反向传播、优化器、世界、标签和权重候选调用均为零。

唯一重构执行为真实工具 session 2172，最终 exit 0。CPU 4.772730417 秒，worker wall 11.703457996 秒。实际终态、代码、输入、协议与 root 审阅记录均保留。此结果只确认输入恢复，尚未确认 hidden48 可重现。

| 产物 | 字节数 | SHA-256 |
| --- | ---: | --- |
| PUBLIC43.f64le | 787072 | 21b99820dfa0db94b1487d160548cb30bc718982456fe39ffee006dc34bbc412 |
| X85.f64le | 1555840 | 68a8ce70ef1aaf8937c26ba4182b24fb57bb50563756d7a3b381458867539abe |
| XBAR86.f64le | 1574144 | 8406b056cc51f9be043bc5bfa8d987574d7ba62cf6ea5a4b463886125de6465e |
| RESULT.json | 1314 | 97750eb0ec80cda94bace4480f7308067d0add45fcafda3cae058ff1af1b09c6 |

原始 source、design161 与正确 Dec18 fresh128 的世界输入、保存特征、baseline H49、BP4 和全部行身份已逐 SHA 恢复。误检的 Dec17 fresh128 输入有不同世界身份，明确排除。原 Library 503 是整体技术失败，没有 installed/warning/transfer entry；获准的唯一同源技术重取及成功终态均保留，没有改换来源或输入。

## 下一步待审：有限基线隐藏层逐字核验

已准备一次 2288 行的原始逐行表达式：`z = W1 @ np.r_[pub43, mass33, bank9] + b1`，然后 `h = np.tanh(z)`。禁止换成批量 GEMM。使用未修改的实际 BP4 F32 参数解码为 F64，与原 H49 前 48 列的 109824 个 F64 字逐字比较。

预算为 2288 行 GEMV、2288 次 tanh 和 109824 字比较。public43、represent、输出头、Actor、DP、反向传播、优化器、世界、标签和权重候选全部为零。保存完整实际 z、h、差异 mask 和每行差异数，不因差异选择子集或调整平台。预备执行目录不存在；本档案形成时尚未启动此计算。

本地预备 profile 绑定 Python、NumPy、SciPy、两个 BLAS 映像、libc/libm、单线程环境、affinity 和浮点舍入模式。原 design/fresh 平台存在差异；profile 文件内容相似不能当作同源证明。即使有限 2288 行全部逐字通过，也只证明这些输入与当前未修改 checkpoint 的一致性，不能推广到所有输入、未来参数或原平台身份。

## 优先云端路由的实际输入体积

只做字节读取、原始 H49 字节切片、SHA 与压缩测量，未调用模型。完整输入身份和 2288 行顺序保持不变。采用 H48 全输出和 design/fresh 分域 SHA 的版本，不携带完整 expected-H 数据，但遇到差异时必须保留并通过正常产物下载取回全部 actual H48/Z48，禁止自适应重跑或挑选匹配行。

| 输入方案 | 原始字节 | gzip/tar.gz9 字节 | Base64 ASCII 字节 |
| --- | ---: | ---: | ---: |
| X85 单独 | 1555840 | 579603 | 772804 |
| source + X85 + BP4 + 原 H49 + 参考元数据 | 2501479 | 1453490 | 1937988 |
| source + X85 + BP4 + 完整/分域 H48 SHA + 参考元数据 | 1606195 | 609499 | 812668 |

上述体积尚未包含外层 loader/JSON 开销，已经超过 parent 报告的 262144 字节标准内联限制。主 agent 已实际完成标准 HeptaCompute readiness evaluate：job1a293844efe-774e-c549，2026-12-20 12:54:14–12:54:41 UTC，exit 0、output_complete；3 个 Colab authenticated/ready=true，3 个 Kaggle HTTP_ERROR/ready=false，0 plan/execute/allocate。因此本次采用有限本地隔离 CPU 核验的原因是完整输入不符合已核实标准路由的输入合同，不能写成 Colab 不可用，也没有盲目 launch Kaggle。

测量 ZIP 只用于体积证据，现有本地协议不能直接作为云平台可执行协议。未来若云 route 可用且输入合同满足，必须另行观察、冻结和审阅实际云 profile。

## 结论范围

本档案封存已完成的输入重构和未执行的隐藏层核验准备，不声称编辑带来模型收益。固定 H/body、固定 2288 标签、受限 Q147 编辑已由另行证据中的严格必要不等式判为不可行；本工作为之后单隐藏单元 86 维表示编辑恢复真实输入基础，不继续拟合同一不可行固定 Q 目标。
