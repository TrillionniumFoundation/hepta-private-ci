# Colab image 环境与原件身份：真实 import-only 结果

本次 v2 请求已实际完成并收集，路由终态为 COLLECTED，本次 owned runtime 已正常 released。探针耗时 3.719210890999875 秒，模型构建、前向、loss、NDU root、speech checkpoint 读取均为 0。这个结果证明一条当前可用的环境与数据通路，不是图像或语音质量改进。

四份原输入共 424,592 B；CPU600 attestation 和探针均核了前后字节身份。22 个原 FP32 image 参数转为 FP64 后的 68,592 个词与 e470 历史参数身份全部吻合。十份固定原 source 逐字校验通过，原 image/HCSN producer 类型和构造符号可导入；构造函数未调用。

真实环境是 Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6，区别于原 e470 的 3.12.3 / 2.9.1+cpu / 2.3.5。相同参数并不证明跨 Torch/BLAS 前向结果逐位一致。原 e470 的 image 预测与 NumPy 行损失没有保留，本探针没有恢复这些历史数组。

实测单核 affinity、Torch 线程 1/1、AS 16 GiB、CPU soft/hard 550/560 秒、FSIZE 4 MiB、NOFILE 64；探针自身另设 60 秒 alarm。UID/EUID 实际为 0 且有 capabilities，DATA/NPROC 无限制。因此不继承非特权 NPROC 资格、不声称 cgroup 2 GiB 或整树 CPU/RSS 硬限。

H execute 与 collect 均 exit 0，远端 submit_attempts 为 1，cloud_execution_stopped 为 true，release_submit_attempts 为 1。完整原 router、进程回执、attestation 与 stdout/stderr 私有保存。公开投影保留原文件的 bytes/SHA256、输入和源码身份以及实际限制，去除账户与 endpoint/path 定位。

新 8×B8 image-only 科学候选仍待源码与费用合同审阅。它将独立保存原 FP32 /255 后转 FP64的 target、同批新预测、Torch 和 NumPy 两种行损失、NumPy atoms 与精确一二阶统计量，并与历史已保存 Torch 行值作明确有限的对照。新数组将记为新环境下的原 producer 计算，不替代未保存的历史 NumPy 数组。

此前错版源码 pin、旧输入位置缺失、保留 artifact 名冲突、原 v1 计划过期、本地 0 B 意向回执和 inventory 范围限制均保留在 FAILURES_AND_RENEWAL.json。原 v1 的正常路由终态为 EXPIRED、effects 为空；新 v2 只更改请求身份。没有改写旧 lease 或把准备失败记作科学负结果。
