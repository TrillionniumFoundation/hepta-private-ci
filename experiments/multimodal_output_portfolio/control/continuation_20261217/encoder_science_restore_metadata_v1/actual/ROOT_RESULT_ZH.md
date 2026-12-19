# 科学环境恢复：依赖前置观察实际结果

本阶段实际 job 为 1a28c179f7f-774e-6f75，请求 digest 为 98015b0c9057fb3b9be3ff09d02ca58047aa8e87fcbf7be6c471eb8fd6286b6f。正常终态 succeeded／exit 0，stdout 42,212 B、stderr 0 B，输出完整并确认发布。完整 receipt blob 为 c92f90d37e8da62eefb8a2e5243da5ed525aa958，SHA256 1902c9462976ee8494a0b1e115eca4c61030ae1f51c3d5327a8e47e7c6e40f20。

源码 305 行已由 ROOT 全读、独立同审并核 PROCESS／INPUT／CREATE；源写入后一页正常 H 完整读回与 CREATE 的 base64 完全一致。第一次源写入连接失败后，正常 file_info 证明目标不存在，再进行 create-only 写入；该失败及缺失观察原文保留。终态查询的第一次 SSH 失败也保留，不把通信错误当作业失败或重跑理由。

| 观察对象 | 实际结果 |
|---|---|
| 原 24 个固定 wheel | 19 个完整 SHA256／内部 METADATA 核验通过，共 4,124,324 B；5 个逐路径缺失 |
| 5 个缺失 wheel | av、hf-xet、pygments、tokenizers、transformers；声明合计 51,226,441 B |
| 原 14 个 source METADATA | 本次逐文件观察全部不存在，不能继续当安装来源 |
| 原 14 个 RECORD | 全文核历史大小与摘要后保存；它们不证明包正文仍在 |
| 新固定官方来源 | 14 个相同版本加 pip24.0，共 15 个 wheel 身份，声明合计 234,425,029 B |
| 官方 METADATA | 14 个原依赖与历史完整 METADATA 摘要一致；pip 单独固定 |
| 网络观察 | 32 logical calls，0 redirect，读入响应正文 1,368,652 B |
| 本次开销 | wall 50.694072865881026 s；CPU 2.864494 s；maxrss 38,068,224 B |
| 本地证据 | receipt 前 99 个文件共 3,534,976 B；ROOT 本阶段收取完整主回执，未声称 99 份均已逐份回收 |

两份 CPU wheel 的声明身份：torch 196,253,677 B，SHA256 5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f；torchvision 1,715,515 B，SHA256 87631236a47be98ab21301e8cb4fc1cbb9325fe0aa7a022e18d2f894087b68c3。它们只是本次官方索引／METADATA／HEAD 观察得到的冻结下载输入，完整 wheel 正文仍需实际下载和校验。

complete=true 指前置观察完成。原件的 environment_restored=false、model_imported=false、wheel_bodies_downloaded=false 均保持；没有安装、模型加载、encoder 或训练。下一步按这 20 个缺失或新选固定文件的总大小 285,651,470 B 设计有界下载，复用已验证的 19 个原件，随后进行独立的离线 39 包安装与实际 API 核对。

120 s 外层、256 MiB MemoryMax、CPUQuota100、nice5 不变。95 s 内部检查点和 10 s socket 时间不是完整进程硬上界；成本在最终回执序列化前采样。未新增自动重试、版本浮动、GPU 包替代或未知成本归零。
