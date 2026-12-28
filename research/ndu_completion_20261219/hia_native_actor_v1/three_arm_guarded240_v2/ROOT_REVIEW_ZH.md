# HIA 输出投资组合评分：三组对照实际结果

## 结论

固定 240 行公开状态、同一 guarded 参数和同一原生 ELF 上，原 Reader、融合 Python、融合 HIA 的返回分数及动作完全相同。
Root 独立复核通过 17,288 项检查，接合原 H 日志、22 个完整输出、原始传输回执、2,880 行结果及计时。
该有限工作负载的 measured compute wall 比值为 Reader/Python=5.393715，Python/HIA=6.431086。

结果支持把确定、密集、重复调用的评分算子放入 HIA 原生实现。
当前运行没有新 encoder、生成器、参数更新或 NDU flow，不能据此给出全模态模型训练或端到端推理的加速倍数。

## 同一函数与三组实现

每行两个 384 维向量、32 个控制量、4 个合法动作标志；三组共享 3,204 个参数及既有 READOUT。
原 Reader 每行实际调用 8 个 critic HEAD；融合实现利用本固定模型的 zero query/key、单行 attention 和共享投影结构。
融合 Python 保留精确整数舍入/裁剪语义；融合 HIA 调用先前已执行、核验的 ELF，本次没有重新汇编或生成 ELF。
R/P 同时包括消除重复/已知零运算及校验、计数、对象构造的 API 差异。
P/H 保持相同融合数学函数，同时包含 Python 整数操作与 ctypes 入口开销差异；比值不是单一指令或语言的普适指标。

## 实际计时与工作量

每组一次 240 行 warmup，随后三轮 RPH、PHR、HRP 轮换。下表仅累计三轮 measured compute，warmup 原记录完整保留。

| 实现 | measured wall，秒 | measured process CPU，秒 | 含 warmup 实际行数 | 实际 HEAD/native 调用 |
|---|---:|---:|---:|---:|
| 原 Reader | 1.413904118 | 1.409655568 | 960 | 7,680 个 critic HEAD |
| 融合 Python | 0.262139213 | 0.260041843 | 960 | 0 |
| 融合 HIA | 0.040761264 | 0.038898677 | 960 | 960 次 native；加载 1 次 |

共 12 pass、2,880 行、11,520 个输出分数及 2,880 个选择。
两个 Python 组的 15,360 个投影分量与既有 READOUT 全等。
960 个 native 完整 40-byte 输出逐字节按 little-endian 有符号整数解码；
4,800 个返回 word、status、输入、参数及输出 guards 全部对应。

计算段包含 loop、计数、原 Reader 内部检查或 ctypes 调度。
HIA 解码与事后验证单列，Python 返回对象构造在其 API 内。
输入全读、registration/packing、ELF 检查/加载、buffer 准备、journal、decode/validation、持久化分别保留 wall/CPU，均是真实开销。
三轮轮换不能证明统计显著性、多设备收益或未来样本泛化。

## 原执行与持久化

材料化 H：rog/1a2ba1e5900-49c7-2147；digest 781fdcb8af7f31dfe28c25fedbbf4cdc782e43ff6a4bcc3ee243e3a36f036b51。
benchmark H：rog/1a2ba1f3aa1-49c7-215d；digest 82df4610b7024aeb77aacba31c55b49dcd165ad012333446affcb644d377e514。
两者 H0、complete、durable、stdout/stderr 双 EOF；分别 34,068 / 183 bytes stdout，stderr 均 0。
Root 从原 bytes_hex 重构 stdout，并保留精确 64-bit fingerprint。

12 个材料化文件、61 个受保护原文件的全文 pin 和前后元数据接合。
22 个原输出共 1,024,468 bytes，从原多文件或固定 version 分段回执完整恢复。
72 个 runtime 文件、94 个 module 的观察结果保持一致，原 raw memory-map pin 单独保留。
27 条 journal 全写入并 fsync；H 保持 120 秒、1 GiB、CPU100%、nice15，work90/final110 秒。

## 原失败与修正

v1 源码有三处 journal 旧 literal，Root 在 benchmark 派发前发现。
v1 只材料化，没有执行 benchmark；v2 只改这三处 literal、专用 namespace 和受保护文件列表。
计算核、输入、参数、顺序和预算未改。v1 全源、原材料化 H、未派发声明、精确差异均保存。

实际输出读取有一次 INVALID_ARGUMENT，其中 RESULT 超过多文件接口的单文件上限。
随后用固定 version 的分段全读恢复；原错误保留，没有重跑 benchmark。

Root 初次源码检查漏处理 binding.plan.root 的 namespace；保留失败和 exact 修正后 454 项通过。
Root 初次实际检查把 pre-output-scale 最小间隔 2,074 当作返回 score_raw 单位。
第 217 行实际最小返回间隔为 33,980,416=2,074×16,384；修正该断言后 17,288 项通过。
两次 Root 检查错误及修正均保留，原科学结果和目标执行未变。

## 与全局 NDU 接合的剩余工作

本次闭合固定评分核的运行等价及实测 API 开销。
原 owner 服务时钟、名义 MAC、故障律、参数和 NDU 未重新定义；须接合真实 runtime 计量后再修改成本模型。
通用 HIA 后端证明、自然全模态生成器、训练 Jacobian/权重编辑、独立 holdout、模型级质量仍需各自证据。

源 v2 blob fd2bbe355fcc89281ef078e5c7df2b696d22822d，1057190 bytes，SHA256 a065dc3fd14b63883fab9ade3b8b34760b771e9a9b7f8d5aee520639284130ca。
实际 blob 311b4025d82001e4af967944a439822951ff03cd，3067215 bytes，SHA256 d0a82d71d7f5f65df0555a88119cb60fe90734d7b86ee881d403180653f4523e。
UTF8 envelopes 保留完整原内容；standalone 视图及 Root 检查器用于复现审阅。
