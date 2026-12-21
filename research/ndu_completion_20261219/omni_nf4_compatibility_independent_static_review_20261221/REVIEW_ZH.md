# Omni T4 / NF4 兼容探针：独立静态审阅

## 结论与范围

修正版四份输入经全文静态审阅，未发现剩余的确定错误；两份 Python 源通过实际 AST 解析，父脚本内嵌 CHILD 与 probe.py 逐字节相同，内嵌五个 wheel 记录与 WHEELS.json 对象完全一致，审阅前后源身份不变。这里没有安装包、导入候选或第三方计算包、执行探针、启动 CUDA、加载 checkpoint 或训练。结论不代表云端依赖或 NF4 算子已经运行通过。

修正版固定 probe.py SHA256 为 90f532154cf4de784b090b282f5c1eb44939ce321c703cef90031e403b98fc19；父脚本 colab_nf4_compat.py 为 3a17fd3f62dfb0da1d9442b0d6d0e88e5687ded6e5c43f62f25d5aa990dc0686。协议及 wheel 清单未因本次修复改变，完整身份见 AUDIT.json 与 candidate_v2/。

## 初版发现与实际修正

初版快照和 CANDIDATE_V1_AUDIT.json 已原样保留，不能把这些缺口改写为从未出现。

1. 初版只记录输出形状，allclose 可发生广播。修正版在做任何差值前检查 dense 及其参考为 8×64、NF4 输出为 8×64、解量化权重为 64×64；NF4 参考形成后也先检查 8×64。由此避免形状错误通过广播成为数值通过。
2. 初版安装失败时，固定六产物收集可能遇到尚未生成的 probe JSON 和日志。修正版 finally 为不存在的文件生成明确 not_started 或 missing_result_after_attempt / missing_stream_after_attempt 记录，标注 created_by_parent / created_placeholders，保留 actual_exit=None，不把占位称为探针执行或成功。日志 hash 也移入 run 的 finally，超时时已存在的日志可被保存。
3. 初版将 NF4 输出 dtype、设备作为描述字段，未作为判据。修正版要求 NF4 输出 F16，输出、packed weight、解量化权重均在 cuda:0；dense 也要求 F16 / cuda:0。

## 数据、依赖与数值边界

五个替换包为 Transformers 4.51.3、bitsandbytes 0.51.0、Accelerate 1.6.0、huggingface-hub 0.30.2、tokenizers 0.21.4。父进程以官方直接 wheel URL 和 SHA256，通过 --no-deps / --only-binary / --require-hashes 安装到新私有 target；五个 wheel 申报总大小 64,560,763 B。子进程检查版本与真实模块路径。额外 32 个基础包仅查询安装 metadata，不导入；这不是基础云镜像的完整依赖锁定。

固定输入及权重由 arange 有理数构成。F16 与对应 F16 张量的 CPU F32 乘积比较；NF4 与实际解量化权重的 CPU F32 乘积比较，均使用事前固定 atol=0.002、rtol=0.002。NF4 与未量化乘积的差异另报，并不充当量化质量保证。成功路径的线性 MAC 计数为 GPU F16 32,768、GPU NF4 32,768、两次 CPU 参考合计 65,536；量化、反量化和其他校验不属于这些线性 MAC。

Linear4bit 初始化仍使用 RNG；固定权重随后覆盖初始化。因此“零生成采样”与“零 RNG”须区分。该探针没有 Omni checkpoint、FunASR、音频/图像/视频任务，也不证明 8B 模型能装入 T4 或保持生成质量。

## 退出与证据边界

正常直接子进程由 subprocess.run 实际等待；超时保留 timed_out，不能从其 JSON 推断已经获得确定的子进程退出码。最终仍需 provider 权威终态以及真实产物收集与资源回收状态。源码明确不声明后代 ECHILD。

finally 的产物策略解决普通前置失败导致未启动文件缺失；文件系统不可写、进程被硬终止、尚未进入 finally 等情况下仍可能无法完整产出，不能把静态策略当作任何失败下的完整性保证。完整成功须结合父进程实际退出、probe 原件及云任务终态，不可只读 passed 字段。

本审阅的 stdlib 检查实际退出 0，原始工具回包保存在 STATIC_CHECK_EXECUTION.json；它只运行审阅辅助程序 static_check.py，没有执行被审源码。
