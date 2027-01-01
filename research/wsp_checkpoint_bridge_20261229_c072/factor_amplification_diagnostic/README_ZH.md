# 原 parent/child 因子的精确聚合诊断

**唯一一次只读作业已完成。** 五组存在的因子均有非零实数 BA 和有限放大量；parent ACT adapter 明确缺失，没有补造零因子。本结果描述当前固定因子的代数尺度，不将一般舍入反例归因于实际 checkpoint，也不声明其 native 数值路径安全。

原 [RESULT.public.json](RESULT.public.json) 为 6,229 字节，SHA `398a650653e2f46ece74b7ebab10903078eacd6734bdc636d8518a39a1c67ea6`，保存全部约分后的精确有理数。下表只是小数显示，判定和恒等式核对均使用原有理数。

| checkpoint / 层 | ‖A‖F² | ‖B‖F² | ‖BA‖F²（实数乘积） | κF²=‖A‖F²‖B‖F²/‖BA‖F² |
|---|---:|---:|---:|---:|
| parent / scorer.1 | 0.146656189680 | 7.090969115e−6 | 5.334920839e−7 | 1.949296986706 |
| child / scorer.1 | 0.217791634546 | 2.862657265e−4 | 4.161747391e−5 | 1.498079403238 |
| parent / scorer.3 | 0.086361074035 | 9.741537314e−7 | 8.412896252e−8 | **精确 1** |
| child / scorer.3 | 0.097947919139 | 5.057297550e−5 | 4.953517715e−6 | **精确 1** |
| child / act_head.2 | 0.009512850703 | 1.991861742e−4 | 1.894828337e−6 | **精确 1** |
| parent / act_head.2 | — | — | — | **adapter absent** |

## 能据此说什么

这五组实际因子没有出现“非零 A/B 但实数 BA 精确为零”的情况，因此不能将独立合成双通道的零乘积例说成当前 checkpoint 的实际结构。两个 W1 的放大量平方约为 1.95、1.50；没有预设“病态/安全”阈值，也不据其大小选择后续编辑。

三个非零 rank1 外积的比值必定精确为 1，这是代数性质，不是 native 舍入安全测试。本指标不是谱条件数；因子方向和表示都会影响它。它不证明当前错误来自浮点相消，也不证明所有中间量、kernel 或潜在新因子表示的误差受控。

这里计算的是每个 adapter 自身的 **实数 BA**，不是完整 base+adapter 权重，也不是 child−parent 编辑量。特别是 child ACT 的实数 BA 平方范数 `1.8948283367549608e−6` 不能替代此前按固定 RNE32 合并语义计入父预算的开销；两者的定义不同。没有修改或重判此前的编辑预算与严格区间结论。

## 执行范围和证据

冻结协议 [PROTOCOL.declared.public.json](PROTOCOL.declared.public.json) SHA 为 `ce72bc0c6db77b92c621715aa2aa48ca7b8033fe3bf55f6fac26ef23e7f5dff5`。数学和整数尺度见 [MATHEMATICS_ZH.md](MATHEMATICS_ZH.md)。两个 source、数学文件均按该协议固定；bounded-I/O/IEEE 解码 helper 复用此前已审原字节，没有重跑旧 79 个控制。

唯一 job 为 `1a2c59b35fc-49c7-1df2c`，原 idempotency key 为 `c072-factor-amplification-20261229-v1-ce72bc0c`。在 pocket4 的标准库 Python 3.14.4、512 MiB、单 CPU、nice 15、60 秒合同中完成。原工具终态为 `succeeded / exit_code=0 / output_complete=true / output_durable=true / terminal_publication_confirmed=true`，无超时、OOM 或自动重试。

脚本记录墙钟 0.006959988 秒、CPU 0.006699338 秒，峰值 22,773,760 字节；这些脚本计时不包括源准备、传输和工具往返。实际处理 4,692 个因子标量、7,808 个 BA 输出标量、13,952 次 BA 乘法。读取并重新核对原 job、candidate manifest 和两个小 adapter，原输入未变。没有读取历史 32 条特征或完整 base，没有 SVD、重平衡、forward、训练、候选生成或权重修改。

执行前审查见 [SOURCE_REVIEW_ZH.md](SOURCE_REVIEW_ZH.md)、[ROOT_SOURCE_REVIEW_ZH.md](ROOT_SOURCE_REVIEW_ZH.md)；原执行记录见 [EXECUTION.public.json](EXECUTION.public.json)。会话中断清空了临时工具存储后，直接只读原 job 的 request、started、exit 与 witness 文件恢复回执，逐字节摘要和 job/nonce/退出绑定均已复核，**没有重放 process_start**。原 RESULT、协议与源码保持原字节。

原始私有回执位于 Git 外的工作区 `private_factor_amplification_diagnostic/`，其承诺见 [PRIVATE_RECEIPT_COMMITMENTS.public.json](PRIVATE_RECEIPT_COMMITMENTS.public.json)。原权重、原因子数组和任何候选文件均不进入此公开研究包。

根审 [ROOT_RESULT_REVIEW_ZH.md](ROOT_RESULT_REVIEW_ZH.md) 与独立审查 [RESULT_REVIEW_ZH.md](RESULT_REVIEW_ZH.md) 均已完成，只读核对公开有理比值、计数、身份和生命周期，没有重新计算私有矩阵或增加科学运行。独立整数重聚合记录见 [INDEPENDENT_RATIONAL_READBACK.public.json](INDEPENDENT_RATIONAL_READBACK.public.json)。本目录全部公开文件的大小与摘要由 [manifest.json](manifest.json) 固定；原私有回执与原因子不在清单内。
