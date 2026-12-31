# KL 编辑对照：已完成的输入提取阶段

本阶段复用固定公开 Pythia-14m 的 V3 原生结果，提取供后续 λ=0 KL 候选使用的输入包。V3 基线补丁保持原字节；这次没有新模型加载、forward、优化器、SVD 或新候选写入。

新预处理源码先经完整审阅，随后唯一一次资格执行通过 8 组、48 项断言。资格只解析 5 个合成 NPZ / 15 个 NPY，原始 NPZ 为 0，并包含实际子进程的非法 schema 拒绝路径。

实际提取随后执行一次：原完整 ZIP 身份匹配，22 成员目录绑定，只展开指定 9 成员；4 个原 NPZ 各解码一次，共 12 NPY。603649 次 exp 和 12 次 fsum 全部返回并通过有限性门，未发生下溢零。源码及 7 个原输入前后 SHA 一致。

输出 CAPSULE_DATA.bin 为 26296 B，CAPSULE.json 为 92818 B，总计 119114 B。二进制包含 12 个目标 hidden、32 个保护 hidden、原/旧 V3 三行权重及指定三行 logits 等原始字节。JSON 绑定来源、数组布局、旧调用/前缀、完整词表最大值与非编辑区字节摘要，以及 binary64 近似概率质量。

实际 child CPU 1.907662 s、wall 2.067108742 s、peak RSS 65728 KiB；operator 自身 CPU 0.014475371 s 单列。资格 child CPU 1.020844 s、wall 1.502699284 s、peak RSS 17664 KiB，包含嵌套 CLI 对照；嵌套成本不再相加。全部参数、限制和计数见 RESULTS_PUBLIC.json。元数据审阅与 Library 上传成本未并入上述进程测量。

概率质量由已记录 Python 3.12.16 的 math.exp / fsum 计算，逐项保存 binary64 十六进制值。后续 Fraction 归一化将精确处理这些固定近似值；本阶段没有实数 exp 的区间包络，不把它称为真实 softmax 的精确有理表示。alpha 同样是固定 F64 近似。新候选的原生 margin≥1、保护差≤1/5000 及新文本保持比较，必须另行实际验收。

CAPSULE_PROTOCOL 和 SOURCE_FREEZE 是执行前固定原件，其中“尚未执行”描述其冻结时状态。完成状态以本报告及 RESULTS_PUBLIC.json 为准；原计划未事后改写。两次 Library 字节恢复只恢复环境重建丢失的原始包，不重跑旧模型或原数组审计。

完整私有原始回执包：PFT_KL_Capsule_Actual_V1_Private.zip，91023 B，SHA256 c7ecd51626bc53bac9cd48a8639d4edbb05956967e87d3637fb3613ef42053bc；Library ID libfile_fde3_f-7b8adae8fad88191a35c2b8c3a47f24d_8da960a3c0b48191a74898256d846263。公开源码、冻结计划和输入包在本目录保留。该阶段完成准备工作，不代表新 KL 候选、一般知识保持或去中心化训练已通过。
