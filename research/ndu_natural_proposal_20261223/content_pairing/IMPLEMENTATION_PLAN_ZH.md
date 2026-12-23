# 已保存训练树的跨目标内容配对诊断：源码计划

状态：仅源码与归档目录元数据预读，尚未实现或执行诊断，尚未读取新的质量数值。该计划不改变已有模型、32 步/两步候选、first-pass 选择或任何已保存结果。

## 1. 输入充分性与固定范围

参考说明为父目录 INPUT_DEPENDENCE_DIAGNOSTIC_ZH.md，SHA256 为 220e6a17002a073b9640b8807f145fee3deecfdfcf3b0110803f4efb768dd097。原始能力 ZIP 固定为 47,396,463 字节、SHA256 e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f；其 a16 独立完整审计已经由根节点首次执行并通过。本诊断只引用该完整门槛，不再运行完整训练审计。

只读 ZIP central directory 已确认以下五组各有 tree_00.json 至 tree_07.json，共 40 棵树：actual/initial、actual/supervised_08、actual/supervised_32、actual/joint_01、actual/joint_02。目录中还有 43 个文字、190 个图像、267 个音频、262 个视频 content-addressed 原件。这只是文件清单观察，未解码这些原件或读取树内分数。

冻结 a16 schema 要求每树完整保留 76 次 payload occurrence、73 个叶来源、9 个政策节点、每叶原整数质量与四模态 payload 索引；独立 codec 可从实际 TXT/PNG/WAV/AVI 字节重建既定整数样本。因此对离线内容评分，现有原件充分。原始 head 张量未保存，但本诊断不需要从 head 重演 argmax 或重新生成。

五组全部纳入，分别记 initial、head8、head32、joint1、joint2；不会根据新诊断挑选、删除或代替任何检查点。每组固定同一原训练上下文顺序 8..15。

## 2. 严格 train-only 的读取边界

本轮不实例化 BankAudit，因为其构造器会重新 hash 全部 295 件。改用只读的新输入 helper，固定读取并核验已封存 result.json 和 BANK_MANIFEST.json 的完整 SHA，依据其中已固定的 295 件身份表，仅打开八个 train 上下文的 32 个 clean-target 文件。前后核验这 32 件实际目标与两份元数据；eval 原件、受损输入、embedding 文件均不打开或解码。既有完整 295 件审计来自 a16 原证据，不能把它写成本轮重新进行了全 bank 核验。

可复用不改字节的 audit_bank.expected_files / original_bytes 和 audit_codec.decode / quality，实际新来源闭包明确列入依赖 audit_bundle。调用目标只由固定 train 上下文及 manifest 指定，不接受任意调用者指定的目标列表。输出路径在任何 mkdir 之前与 bank/source/archive/original audit 目录隔离。

所有目标仅送到离线 codec/quality 函数；新程序不导入模型、encoder、Torch、NumPy、SciPy、优化器或 actor，不调用任何模型前向或树生成器。

## 3. 精确计算与必须保留的全部表

对每个 checkpoint、每个输入 i、每个目标 j、每个模态 m，使用原叶质量 count/1024；73 个叶不得去掉、重抽或当作 IID 样本。

A_m[i,j] = sum_leaf count/1024 * q_m(original_payload, train_target_j)。

联合内容必须先在每一个原叶上计算 G = sum(q_m)/8 + min(q_m)/2，再按原叶质量求和。不能把 min 放到期望外面。所有值使用 Fraction，保存规范化的十进制 numerator/denominator 字符串；浮点只允许展示，不参与零值或正负判断。

输出 5 checkpoint × 5 指标 × 8×8 = 1,600 个完整精确单元，另给每表 D、B、Delta=D−B。原费用与带费用 CE 不进入内容配对差；本诊断不会重算或替换既有 CE。

“行常数”必须区分两个命题并分别输出：
- all_rows_identical_across_inputs：每个固定目标列在所有输入行是否完全相同。这是共同输出律的必要评分性质。
- each_row_constant_across_targets：每一输入行对八个目标的分数是否相同。这是另一个性质，不能作为输入无关的同义词。

每表还保存每个目标列的 max_i−min_i，以及每行对其余七个目标的完整配对贡献。Delta 为零不证明条件输出律相同，正值只说明这八个既定输入/目标在原代理指标上的有限配对优势。保留负值，不计算路径 bootstrap、IID 标准误、显著性 p 值或按结果重选 checkpoint。

## 4. 评分缓存与完整可重建证据

对 (modality, 完整原对象字节身份, 完整目标字节身份) 缓存既定 q 值，可避免重复 SSE；缓存不改变 occurrence 或 leaf 质量。不同来源即使字节相同仍在 40 棵原树的 2,920 叶账本中分别保留。

保留完整对象×目标的精确评分表、所有 40 树 SHA 与 73 叶的原 count/四 payload 索引、五个 checkpoint 的完整身份，以及每一个 A_ij 的加权来源。原 media 全字节仍在已保全的原 ZIP 与 bank；新输出用固定整包 SHA 和成员身份引用，不复制整47MB ZIP。

对角 j=i 逐 occurrence 精确比对原保存 modal quality，并逐叶比对原联合内容 G，再与五个原 summary 的 exact_modal_quality / exact_expectations.G 比对。任何不等保留全输入与差异，整个新诊断不得写 PASS。这里重算的仅是原字节的内容质量，不是重跑原模型或旧完整审计。

## 5. 最小实现文件与预执行门槛

拟新增三个各小于 500 行的模块：
- pairing_inputs.py：固定源码/档案/原审计/32目标准入、路径隔离与前后身份；只读取上述固定训练文件。
- pairing_scores.py：唯一精确加权与矩阵统计；完整缓存评分、叶账本与全部正负结果。
- run_content_pairing.py：单次入口、完整 stdout/stderr/真实退出码、失败前缀、输出完整 manifest 与私有 ZIP。

另用一个小型合成资格脚本验证手算对角/非对角差、相同行必为零、行不同但差为零的反例、负差保留、先取 leaf min 再求期望、非法总质量拒绝与 train-only 路径守卫。合成原件独立封存；不使用真实目标来调试数值门槛。

实际诊断计划一次标准库 CPU 进程、600 秒外层上限，超时 killpg 后最多 10 秒回收；输出原始总量上限 32 MiB，超限保留全部已写失败前缀，不删除明细。目录元数据给出的唯一非文字原件比较上界约 6.5×10^7 个整数 SSE 项，采用逐对象解码，避免同时保留全部 PCM 整数元组。该项只是源码工作量界，不是实际运行时间测量。

先交完整源码、精确来源清单、协议与外控做 root/peer 审阅并公开固定；得到明确一次执行 GO 后才读取目标与计算新评分。后续 heldout 必须另外绑定原门已选择的唯一 checkpoint 和新准入；不因本诊断结果改变选点、损失或模型。
