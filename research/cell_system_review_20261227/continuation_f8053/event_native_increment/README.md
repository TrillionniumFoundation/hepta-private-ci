# 完整事件干细胞原生 HIA 前向：v1 → 全输入 RMS v2

## 已经完成的工作

本交付实现了直接赋权 HCSNStem 的完整同构 smoke 前向：32 维输入、两层
64 维隐状态、37,212 个实际参数、256 个 b/ready recurrent state scalars，
以及 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 七个各 4 维矩阵读出。
输入投影、RMS、drive/time/gate/out 矩阵、channel、sigmoid、exp、phi、
全部递推系数、状态更新、残差和读出都在原生 HIA ELF 内执行。
宿主仅传输字节、产生固定源码定义的参数、记录结果和运行独立参考。

这不是此前的 2 参数更新实验，也不是主线 Q24 仿射 renewal 子核。
它是完整同构 smoke 架构的明确数值 profile，不是原 F32 模型的二进制
替代品，不是 0.1B/0.5B/1B 规模资格，也不证明 RSI 或七细胞语义能力。
原有七头仍是显式坐标探针。

源模型固定 a09f6a410113eea200c5d4651d1c61d8dc7e0fea；编译器固定
 e8e4620c38ddad64a57a8fc54aed027fb85b82b7。后端直接生成 x86-64 机器码，
使用 GNU ld 链接；未解析符号仅 abort/calloc/free，没有数学库或宿主数值
回调。编译回执保留 native_emitted_not_executed，执行资格另有独立回执。

## 实际资格与成本

| 版本和环境 | 用例记录 | 原生调用 | 逐标量完全一致 | harness 秒 | 原生 wall 毫秒 | 原始证据状态 |
|---|---:|---:|---:|---:|---:|---|
| v1 ROG operator | 34 | 26 | 271,692 | 3.629803 | 222.155 | 完整保留 |
| v1 local payload | 34 | 26 | 271,692 | 10.149304 | 486.329 | 当时观测保留；本地逐 case 日志随 FS 丢失 |
| v2 ROG operator | 43 | 35 | 626,968 | 8.032242 | 485.894 | 完整保留 |
| v2 local payload | 43 | 35 | 626,968 | 23.884754 | 1,213.582 | 当时观测保留；本地逐 case 日志随 FS 丢失 |

ROG 的两版完整逐 case 记录是本交付可逐项重算的主要执行证据。local 记录是
另两个实际 Linux 执行的已观察结果，不能冒充已找回的原始文件，也不应与
ROG 相加后声称增加了独立科学样本。用例记录包含七头隔离和状态拆分等派生
检查，因此不同于实际 native call 数。

v2 增加 1/4/16 事件零输入、1 个 Q40 单位输入、2 的负幂幅度序列、零/非零
混合与极值初态。它不再拒绝合法的低 RMS 输入。两版都检查版本、形状、参数、
初态、reset 和输入范围，并验证拒绝时调用方输出未变化。七个头分别改权，
验证被改头响应修改，其余头和状态保持一致。参数未被预计算输出替代。

v2 对独立连续 F64 参考（保留原 F32 权重数值）最大绝对误差：

| 项目 | 最大绝对误差 |
|---|---:|
| 所有注册站点最大值，normalized | 2.6242308326374086e-8 |
| boundary | 4.698302746852789e-9 |
| hidden | 4.766630753300083e-11 |
| 七头 | 2.769406926006468e-11 |
| 最终 recurrent state | 5.566176408677848e-10 |

所有预注册每站 1e-6 工程目标均通过，最大有效验收比例 0.0366071。
这不意味着全域误差都小于 1e-6。v1 的全站最大误差为 boundary 的
7.270724022845343e-10，而非 ready 的较小误差。

## 数值域、独立证明与版本保留

v1 Q40 均方要求每层均方至少 1/64；其零能量拒绝记录未删去或重标为成功。
v2 输入/权重/状态/输出仍为 Q40，RMS 内部改为两个 base-2^60 正整数段精确
累加 Q80 平方和，并包含原 binary64 epsilon 的精确 Q80 表示。原生二分根
比较 D*z*z <= sum(x*x)+D*eps_Q80；独立参考使用 Python 大整数 isqrt(S//D)。
算法不同，输出逐位一致。epsilon>0 使零/低能量合法输入有正分母。

协议、量化、非线性近似、逐站误差递推和成本口径均先于测量固定。严格外包
与浮点验收值明确分开。独立复核给出本地 RMS 误差 8001.0000153q <8192q，
证明 wide square/sum/search 的全部中间值 fit i64。全域 RMS Lipschitz 界
可从未改变的预注册 9001 收紧为 1964；16 事件七头理论外界从
0.6730561466292784 改善为 0.03806821336365829。这个界仍然很松，不能
据此宣称全域百万分之一精度。独立证明已恢复、重新执行并保存为
[R3 数值复核](../../continuation_r3_f8053/EVENT_STEM_NUMERICAL_REVIEW.md)，其中包含
v1 舍入估计勘误、精确有理数递推和可运行检查器；冻结协议与实验阈值保持原样。

两次真实编译失败均保留：build_0001 不支持 bool.xor；build_0002 入口漏写
alloc effect。修复 HIA 接线后，build_0003 为 v1，build_0004_v2 为 v2。
没有通过放宽数值阈值掩盖失败。

| 制品 | 字节数 | SHA256 |
|---|---:|---|
| v1 ELF | 68,024 | 838d703fc6643eb7cde60cea0de816d66c7de39393c6a10d2d7975670a022056 |
| v2 ELF | 72,360 | af7c342779e1bc8622210434a5a301479c8bc66c2d5e0bd4c65d801348408047 |
| v1 payload | 97,219 | b4742bfccb38af570f601fe7d3bd0d683495cb5c538031e2b98a4f2f156de4f0 |
| v2 payload | 100,815 | 59267b8a4fb3dc8c35e6ca5bc24304ec815129978525c1a4fa7985e8f8353d87 |

当前 tools 是 v2；V1_SOURCE_SNAPSHOT.json 保存九个准确 v1 源码，
V2_SOURCE_SNAPSHOT.json 保存十一个准确 v2 资格源码。完整 payload 包含对应
ELF、上游模型/参数源码、编译回执与协议。重跑必须用新输出目录。

## 资源、运输与复现

首轮资格使用 operator/local CPU，旧 Colab allocation 已 released。
后续资源复核在 ROG 定位到已有官方 `hepta-compute` 入口，版本
`0.1.11-private-owned-encoder-v1+adoption-v1`。纽约时间 2026-12-27 20:21
的实际 evaluate 显示三个 Colab CPU 账户 ready、三个 Kaggle 账户 HTTP_ERROR，
见 [原始观察](../../continuation_r3_f8053/COMPUTE_READINESS_R3.json)。
因此此前未发现入口的记录不应被解释为云接入不存在。新梯度阶段按同一官方
router 的 plan/execute/collect 合同执行；本表已有 ROG/local 前向记录不重标为云结果。

```bash
python3 cloud_native_event_v2.py \
  --output /tmp/hepta-native-event-v2-new-run \
  --resource-evidence /absolute/path/to/actual_resource_receipt.json
```

需要 Linux x86-64、Python 3、NumPy 和实际资源回执；载荷不会伪造云身份，
不在线下载编译器/模型，不需要 Torch。重新从 HIA 构建则使用 tools 下
build_native.py 和明确固定的 compiler checkout。

本地 /workspace/scratch/f8053e94dd94 在会话中再次整体消失，原因未归因。
ROG 原始资格与源码未丢失。协议、源码快照和 payload 从保留内容恢复，并与
消失前已经记录的 SHA256 严格比对；两个 payload 全部 bytes 身份相同。
README 是恢复阶段重写的说明，未被宣称为某个旧 SHA 的原件。local 两次
重放的逐 case 日志未找回，不从 ROG 日志伪造。见 RECOVERY_RECEIPT.json。

## 仍然开放的工作

本次覆盖完整前向输出、两状态 recurrence 与 20 个声明站点。原 Torch 编辑
cache 另有 equilibrium/events/previous_b/previous_ready 等字段；这里没有
声称复制完整编辑 cache ABI。原 Torch 类直接 F32/F64 对照仍待可用的已授权
Torch 环境；本轮连续参考是独立 F64 实现。有限环境观测不等于断言所有机器
都无 Torch。

大档位规模、正式服务宿主接线、完整原生训练、任务泛化和 RSI 闭环没有被这次
前向结果闭合。下一项明确任务是最后一层 drive/time 全矩阵 temporal
eligibility：第一层和其他权重冻结，整段固定参数，求连续模型导数并与独立
有限差分比较，不把整数舍入函数导数冒充学习梯度。本稳定交付不包含未完成
的 eligibility 实现。
