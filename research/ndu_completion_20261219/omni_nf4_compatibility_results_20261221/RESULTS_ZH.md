# T4 上的 NF4 兼容性实测

固定源码 42c6143 的两次明确执行均保留。首次执行在原 32 MiB 单文件合同下因 pip 的 `Errno 27 File too large` 退出 1，科学 probe 未启动。随后通过正常资源接口申请独立的 research-3600s-128m-v1 合同，沿用同一科学源码和 wheel 锁，实际 provider、安装子进程、probe 子进程均退出 0；原失败没有覆盖。

## 实测范围

硬件是 Tesla T4（计算能力 7.5），Python 3.13.18、Torch 2.14.1+cu130、CUDA 13.0、NumPy 2.4.6。五个依赖 wheel 按完整 SHA256 安装到私有 target：Transformers 4.51.3、bitsandbytes 0.51.0、accelerate 1.6.0、huggingface-hub 0.30.2、tokenizers 0.21.4。没有修改运行内的资源限制或全局包环境。

固定 8×64×64 线性测试执行 32,768 次 dense F16 MAC、32,768 次 NF4 MAC，CPU 参考另有 65,536 次 MAC；量化及其他操作未算在线性 MAC 内。初始化 seed 为 20261221，随后用固定权重覆盖。生成采样次数是 0，但不能写成“完全不使用 RNG”。

| 比较 | 最大绝对差 | 结果 |
| --- | ---: | --- |
| dense F16 对 F32 参考 | 0.00179290771484375 | 通过 |
| NF4 对实际反量化权重参考 | 0.0029449462890625 | 通过 atol=0.002、rtol=0.002 |
| NF4 对原未量化权重 | 0.13850879669189453 | 保留量化误差，不当作等价 |

NF4 输出是 cuda:0 上的 F16，形状 8×64，压缩权重形状 2048×1。峰值 allocated 为 8,547,840 B、reserved 为 23,068,672 B。父进程约 29.944 秒，其中安装约 3.978 秒，probe 子进程约 25.964 秒；这些含初始化与导入，不是吞吐量基准。

完整的六份原科学产物分别位于 initial_32m_failure 和 research_128m_success，包括失败 stderr、成功 probe 的 390 B TensorFlow 信息日志、以及空日志。RESULTS.json 与 PUBLIC_MANIFEST.json 对所有公开字节进行绑定。

## 仍需完成的实际模型工作

本次没有下载权重、加载 checkpoint、执行多模态生成或训练。32 个基础包字段只是 metadata；torchaudio/torchvision 的实际导入及二进制兼容性仍待检查。8B 权重是否能在固定合同下装载、音频模型是否能按全部键严格匹配、以及真实质量与延迟都不能由此小测试推出。

科学作业已停止。之后正常 release 命令实际退出 2，`FIXED_RUNTIME_NOT_FOUND` 出现在 provider unassign 之前；本公开快照不声称资源已释放。端点状态单独观察，保留该运行故障，禁止以改 journal、重绑定或放宽限制替代真实观察。
