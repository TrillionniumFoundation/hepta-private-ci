# Torch 资格产物的静态容量核对

本项只读取冻结科学源码并计算预定数组布局，没有导入 Torch、NumPy 或候选，没有读取
任何科学数组，也没有试跑资格器。绑定的 22 文件闭包为
`16cbaa844f3f0e5dbcca39dd37b18a9a4be598e2a7703fa8813b9ef6d86eafb5`。
`static_torch_capacity.py` 生成 `TORCH_STATIC_CAPACITY.json`，不改变科学协议或审计闭包。

## 493 个完整成功分支的数组体

下表的 byte 数是按源码给定 shape 和 dtype 计算的原始数组容量，整数 ID 按最多 8 byte
计。它不是实测 ZIP 大小；非法输入测试正常完成所保存的非有限值也计入。

| 组别 | NPZ 数 | NPY 字段数 | 原始数组 byte |
|---|---:|---:|---:|
| numerical | 96 | 2,016 | 824,160 |
| FD baseline | 6 | 126 | 57,648 |
| FD coordinate | 336 | 20,496 | 8,889,216 |
| structure | 20 | 310 | 138,368 |
| invalid | 35 | 373 | 79,824 |
| 合计 | 493 | 23,321 | 9,989,216 |

每个 FD 坐标有 61 个字段、26,456 byte：四个 stencil 各 14 字段、6,592 byte，
再加一个 analytic scalar 和 80 byte 的中心差分、Richardson、误差与目标值数组。
这里保留全部 endpoint/stage 坐标和分支标签，没有删字段、降精度或假设压缩去重。

## 格式预算与完整上界的区别

一个明确的条件预算是：每个 NPY header 至多 256 byte；NPZ 每成员允许
`152 + 2 × filename_byte_length` 的 ZIP64、descriptor 与目录开销；每份 NPZ
再给 98 byte 尾部开销，并使用默认 zlib `compressBound` 形式的额外预算。
最长预定 NPY 名为 33 byte，最大单数组为 16,512 byte。
在这些格式假设下，核心 493 份 NPZ 的预算为 **21,511,462 byte**，距 32 MiB
剩 **12,042,970 byte**。冻结的 22 份科学源码本身共 157,931 byte。

这没有证明整个交付包必定小于 32 MiB。`exception_record` 的消息和 traceback、环境与
threadpool 元数据没有静态文本长度上限；完整 `EVIDENCE_INDEX`、结果 JSON、六份原
parent/reference 源、回执、外层 ZIP 和 stdout/stderr 也必须计入。
该条件预算不是 provider 当前压缩实现的实测或无条件证明。

因此，当前没有发现由已知数组布局导致的必然超限，但最终仍须按完整原物字节执行容量
门槛。先保存完整日志和原始结果，再测科学 ZIP 与外包、旁路输出的总量；若超限或主包
缺失，保留 durable host 上的完整原物和失败回执，不能在未保全证据时自动释放实例。
不得通过裁掉数组、改变精度、截断异常或忽略输出容量门槛，把失败变成通过。

此核对适用于当前资格任务，不是全套 batched VJP benchmark 的容量准入，也不评价
Torch 数值资格、推理速度或训练质量。
