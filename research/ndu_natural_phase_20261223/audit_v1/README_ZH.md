# 自然四模态原件的独立读取器

该目录在首次自然 pilot 和训练结果出现前固定读取规则。生产者仍是原来的 21 份科学源码；本读取器使用 11 个标准库模块，依据完整原件重建有限输出 law、NDU 区间和保留决策，不导入生产者、Torch、NumPy、SciPy 或 mpmath。

## 检查次序

首先核外部固定的完整 ZIP、build receipt 和读取器清单 SHA，逐件读取原 ZIP 的 CRC 与文件哈希，再核复制进原件的科学源码、执行入口、环境记录及完整 bank 身份。bank 的 295 个文件在任何目标／输入／向量解码前全部重哈希；末尾再重哈希一次。实际参与者及媒体路径保留在私有 manifest，通用源码只固定身份和 split 顺序。

pilot 只允许 phase_trainable 和 8 个 train context，核一个完整 checkpoint、一个完整梯度、8 棵实际树、72 次语义访问，拒绝任何 eval、proposal 或 oracle 原件。四轮正式训练逐轮核全部候选参数、梯度、实际媒体、联合回报和接受规则；被拒绝的候选仍保留，下一轮必须从最后接受的参数和区间继续。训练的四轮检查完成后，读取器才打开 eval 目标和向量，随后核初始／最终两批评估及固定生成器 oracle。

所有实际媒体对象都必须被完整树引用，所有原 ZIP 文件都必须进入科学或明确的记录核验范围。结束时重核来源、参数、bank、外部 metadata 和完整 ZIP 身份。输出必须位于 bank 外的规范新路径；失败会保留私有的完整 traceback、ExceptionGroup 和失败记录。

## 算术检查与执行记录的区别

媒体质量、整数概率、Q32 回报、联合 584 原子分布、CE 区间、接受／拒绝链和有限策略放宽的 regret 上界由独立实现重算。每个 batch 使用八上下文的联合指数期望，不用八个 CE 的平均替代它。严格接受门是 `L_new - U_retained > 2^-32`；所保证的未量化改进下界为这个差再减 `2^-32`。

参数与梯度检查覆盖每个保存的 F32 字、形状、偏移、SHA、活动标记和参数盒。读取器没有重新执行神经网络、autograd、随机初始化或优化器方程；梯度范数、运行时间、模型头／状态来源和实际执行顺序仍是记录。之前的 Torch 资格提供另外的接口与导数数值证据，不能把本次文件读取说成又独立跑了一遍模型。

固定树 oracle 允许每个公共历史独立选择五个正整数计数，总和为 16。它给出这一放宽策略类的有限经验上界；共享神经 actor 未必能达到该计数表。完整推导见 ORACLE_SCOPE_ZH.md，原区间算术和批次规范分别见 INTERVAL_DERIVATION_ZH.md 与 BATCH_AUDIT_PROTOCOL.json。

## 运行

在具备完整原件的私有目录中运行下列接口，所有 SHA 必须来自已经封存的独立身份，不可从待审文件临时读取后冒称事先固定：

```bash
python3 -B audit_natural.py \
  --archive /private/original-complete.zip \
  --archive-sha256 ORIGINAL_ARCHIVE_SHA \
  --bank-root /private/original-bank \
  --config /private/EXECUTION_CONFIG.json \
  --build-receipt /private/BUILD_RECEIPT.json \
  --build-receipt-sha256 FROZEN_BUILD_SHA \
  --source-manifest-sha256 FROZEN_READER_SHA \
  --output /private/new-independent-audit
```

完整成功读取器不把失败或不完整试验转换为成功结果。原运行失败时，先保全该任务的全部前缀、日志与资源身份，按单独的 transport/native gate 判断能否收件；不能换一个请求 key 重跑来代替原失败。

## 首次资格及已修复问题

本目录保存独立算术、codec／tree、batch、bundle、oracle、bank／state 及 orchestration 的合成资格回执。每项回执绑定它实际检查的源码；其中 schedule／driver 用明确标注的 mock 检查调用次序和保留链，不冒称神经或媒体核验。bank／state 的 38 项检查使用虚构媒体和完整大小的合成参数，仅在测试上下文替换固定 bank 身份；正式读取器无覆盖这些身份的命令行开关。

原 oracle 合成首跑的 descriptor 读取错误完整保留，修正后第二次 19 项通过。bundle 的非有限 JSON 数值问题和 driver 的 bank 内输出路径问题都在真实自然结果读取前修复；对应旧回执、审阅意见和有针对性的资格各自保留。协议不允许根据真实结果放宽区间或接受阈值。

完整源码清单为 NATURAL_AUDIT_SOURCE_MANIFEST.json；具体协议见 COMPLETE_READER_PROTOCOL.json。真实媒体、embedding、权重、逐上下文结果与完整审计输出保持私有；公开内容限于通用源码、合成证据和适当的汇总结果。
