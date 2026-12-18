# 桌面机固定依赖闭包：解析成功、旧安装失败、V3 实际安装成功

2026-12-17（America/New_York）。这份记录保留成功与失败的原件，科学推理尚未开始。

## 结果

依赖解析 V2 原 job 1a2869bd224-774e-3b21 已实际 exit 0，732.9318987359293 秒。在既有任务虚拟环境内完成 dry-run 与 torchvision 元数据关系核验，生成 14 个精确版本、URL、SHA256 的冻结闭包。没有用解析成功替代安装成功。原 full pip_report.json 为 136,866 字节，Git 246608a2d9a780c98a3ec114c8cdf9f08567098c；本次按同一 immutable file version 分三段完整读取，拼接上传后的 Git 对象与原回执一致。

安装 V2 原 job 1a286ad6db7-774e-3c1d 实际 exit 4，8.914932747371495 秒。下载子进程 exit 0；随后把 setuptools wheel 中附带 vendor 的 dist-info/METADATA 误计为主发行版元数据，触发 One bounded actual wheel METADATA。该次没有执行 pip install、import 或科学推理。实际 ZIP 只读诊断发现 setuptools 中共 17 个匹配项，其中 1 个是根发行版，16 个属于 vendor；诊断源码、原 job 状态及 stdout 均保留。

V3 源 36ea70010498bcdada55368e2a56ccc6150ac08b 只读取顶层发行版 dist-info/METADATA，仍要求唯一、未加密、大小有界、名称版本一致，遵循 [wheel 文件格式](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)。它固定并验证 V2 的失败回执，复用原 wheelhouse；完整重算 14 个 wheel 的 SHA256，没有重新下载，没有修改失败证据或放宽运行限额。

V3 原 job 1a286b4e59a-774e-3c7b，digest 07e998352463d7a5aad6a92c3b117aed937d337822eb0940d8325d1989c01479，实际 succeeded / exit 0。whole phase 166.02828738186508 秒，父 CPU 98.229389412 秒，父峰值 RSS 33,165,312 字节。原 600 秒内部/630 秒外部、4 GiB cgroup、CPUQuota 100%、affinity 单核、nice 15、2 秒清理限制保持不变。四个子命令均 exit 0、进程组已回收、清理期限通过：安装 77.59194613713771 秒，pip check 15.553067139349878 秒，五真实导入 56.85689165210351 秒，freeze 9.423736135940999 秒。

14 个 wheel 共 232,314,803 字节；任务准备空间 1,596,762,862 字节，包含保留的旧失败目录。pip check 原 stdout 为 No broken requirements found.。torch/torchvision/numpy/PIL/einops 实际从任务虚拟环境导入，14 个安装版本与冻结闭包一致；Torch intra/inter-op threads 均为 1。导入检查实际峰值 RSS 322,490,368 字节。V3 full pip_install_report.json 136,954 字节，Git 3234e7f7f5ee1d70637964c7523be3f169583a52，同版本三段完整读取后 Git 对象一致。

## 固定版本

| Distribution | 实际版本 |
|---|---|
| torch | 2.14.1+cpu |
| torchvision | 0.29.2+cpu |
| numpy | 2.4.6 |
| pillow | 13.0.0 |
| einops | 0.8.2 |
| filelock | 3.20.3 |
| fsspec | 2025.9.0 |
| jinja2 | 3.1.6 |
| markupsafe | 3.0.3 |
| mpmath | 1.3.0 |
| networkx | 3.5 |
| setuptools | 80.9.0 |
| sympy | 1.14.0 |
| typing-extensions | 4.15.0 |

## 原始证据与下一步

解析回执 SHA256 174249a601326552d79d3fb16229b95f8002ffef01b92f5816dc44e7d7ba4629；失败安装回执 d56848ce2ebbce7321ac9c52fc091e2a4763fb752821d5217732cfd8af5a9beb；成功 V3 回执 4c942252eadd1c99f4657853721c17404edc1abb67f1d8a4d403d7bca29726c3。全部回执、完整 pip 报告、锁文件、原 stdout/stderr、14 份实际 wheel METADATA 共 128,090 字节，以及 H 启动与终态原始文本在本目录。原始 runtime JSON 整数指纹未经过浮点重序列化。wheel 大文件仍保留在原任务目录，不将其重复加入 Git。

该门 model_forwards=0、science_launches=0；依赖可导入不能证明预训练模型的实际运行、质量或 NDU 收益。原 12 项资产传输 job 1a2865fce6c-774e-379d 在 01:25 UTC 查得仍 running；最终执行配置还需固定它的实际成功回执和资产哈希，再执行相同 36-cell 自然图像特征 pilot 的预算准入。原 Colab 科学结果回收仍以其原请求单独核实，不因本安装成功改写其状态。
