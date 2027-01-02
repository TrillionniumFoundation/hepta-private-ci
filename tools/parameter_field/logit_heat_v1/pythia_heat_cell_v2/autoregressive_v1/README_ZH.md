# 固定追加 cell 的完整 Pythia 8 步生成验证

这里验证一次实际完整模型执行，尚未把“保存的 hidden 上 8/8 正确”当作真实生成成功。固定候选是已完成首跑的 `saved_f32`，manifest SHA256 为 `6d5a7f1a2424390b0b002c9902c82815d6d3c0132706facb09d0f1561cb733e8`，没有重新选择、拟合、重解 Gram 或改动旧 head/backbone。

## 预先固定的路径与预算

按顺序执行 teacher-forced 8 步、原 parent 自回归 8 步、追加 cell 的 candidate 自回归 8 步，共 24 次完整 Pythia 前向。每条自回归路径使用自己的实际前序输出；偏离目标以后仍继续自己的路径。没有采样、beam search、EOS 提前停止或失败重试。输入长度依次为 64 至 71，总计 1,620 个 backbone 输入 token。实际 hook 计数必须为 24 个 full model/backbone/head 调用，1,620 个 head 行，0 次模型 head 参数写复制，0 次 backward。

`sequence_driver.py` 的 stub 测试故意让 parent/candidate 从第一个 token 就偏离目标，并核对随后输入没有被替换为目标答案。该测试不加载模型。`fixed_cell.py` 的 F32 计算操作与原冻结 `Residual.evaluate` 一致；小型合成矩阵对照已逐位一致，没有使用实际候选评估或改参数。

完整模型使用原 R17 `FrozenNativeModel._native_call` 与 same-call output-head input hook。`data_model_r17.py` 是原文件逐字节复制，SHA256 仍为 `fa9d29d23d50963260dbd163030c19628e62bf7085c455bc6a7d1c73c7af42e4`。模型固定为 `EleutherAI/pythia-14m` revision `cf967c0a9a04383db6f7b1108d86b2962634b4ac`；六个文件与实际父头原始字节均检查原 pins。代码只在 native F32 logits 外部追加 F32 residual，不调用 `install_head` 或 `restore_parent_head`。

## 原始数据与紧凑传输

原协议引用的两份完整 NPZ 不需要上传。`COMPACT_PROVENANCE.json` 记录它们的源 SHA、被复制的 prompt64/solution8，以及原 target hidden 的 8×128 数组身份。原 hidden 的 F64 值全部可以被 F32 精确表示，转换后逐值验证完全相等。紧凑包不包含未用的 nullspace basis、旧 fit/diagnostic 面板或其他私有输入。候选的四个 NPY 和原 manifest 均保持首跑字节。

`PROTOCOL.json` 保留最初完整源路径作为溯源。运行时的紧凑别名与映射写在 `COMPACT_PROVENANCE.json` 中，整体一起被 `FROZEN_AR.json` 绑定。source-only 常量仅包含本任务已授权生成的候选，以及来自固定公开模型和公开语料的数值输入。它们进入经认证账号的 runtime；没有发布为任意人可访问的 Colab 页面，也不从私人路径自动获取额外资料。

## 正式 public profile

`public-ml-600s-work1g-art32m-v1` 的 source 上限为 262,144 UTF-8 bytes；本入口 72,736 bytes。来源数值、协议和源码压缩后 49,281 bytes，展开 100,896 bytes。这是独立 public source-only 请求，没有 private-input manifest，也没有改变 private offline profile。

在任何模型加载前检查原 R17 所报告的固定 package 版本；不把旧记录当成当前环境探测。实际当前环境若不匹配，任务在模型加载/前向之前失败，并保留版本记录，不自动安装或换版本。当前锁为 Python 3.13、NumPy 2.4.6、torch 2.14.1+cpu、Transformers 5.24.1、tokenizers 0.23.3、safetensors 0.8.0 和 huggingface-hub 1.33.0。旧候选 head 首跑使用 NumPy 1.26.4，故新的 Gaussian/完整模型算术差异单列，不能声称整条旧执行逐位相同。

六个公开模型文件合计 30,264,046 bytes，每个下载一次，实际长度与 SHA 必须精确匹配。下载最多 120 秒，禁止后台下载、隐藏重试、token 或 credentials。随后 child 使用本地文件和 offline 环境。总 profile wall 上限 600 秒，科学部分 wall 上限 450 秒；父进程另有 child timeout，失败保留。工作与 artifact 上限分别为 1 GiB、32 MiB。公开原模型不打入结果包；其实际下载记录和哈希保留。

## 证据与结论范围

逐步保存实际 prefix、hidden、全部 50,304 维原 parent/candidate logits、token 选择、目标 margin/NLL、KL、原 hidden 对比、计数和成本。teacher 的八个 prefix 都与原 capture 比较。candidate 或 parent 路径仅在实际 prefix 仍等于目标 prefix 时比较旧 hidden；偏离后不拿旧 capture 代替真实新 hidden。完整 state/head/backbone 前后哈希必须不变。

四个声明 artifact 为 `AR_COMPLETE_EVIDENCE.tar.gz`、`AR_EXECUTION.json`、`AR_STDOUT.log`、`AR_STDERR.log`，全部写入 `Path.cwd()`。科学输出包含 48 个约 201 KB 的全词表 logits NPY，原始 logits 共 9,658,368 bytes；加 source、prefix、hidden、JSON 和归档头仍在声明 32 MiB 内。失败时保留已经写出的行、错误与部分失败调用捕获。

本验证只能判断这个固定 prompt 的固定 8-token 请求是否真正自回归实现。它不构成一般语言质量、任意编辑、原历史权重恢复、FBSDE 数值求解或 HIA 生产执行的证明。旧 head 首跑在旧自然文本面板上的 NLL/CVaR 退化仍然成立；本步骤不利用这些面板重新选宽度、系数、候选或阈值。
