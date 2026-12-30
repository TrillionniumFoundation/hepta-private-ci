# 共享捕获派生视图的实际资格独审

结论：原始公开记录与归档完整性通过独立核对，共1,869项检查，0项失败。本次没有重新运行模型、求根、训练或反序列化私有Tensor。

## 实际完成的范围

输入是一段既有DAVIS train/bear的frame0–3。image输入是frame3的固定灰度中心裁剪，video输入是同一段四帧；两个既有模型均使用原冻结权重。image输出对应frame3，video输出对应frame4–7。这提供共同来源的派生视图功能接线，不能转述为四模态共同语义训练、独立传感器配对或联合语义收益。

| 路径 | Dense MAC | NN根调用 | HCSN事件 | Owner操作 |
|---|---:|---:|---:|---:|
| 直接原模型参考 | 2,506,240 | 10 | 476 | 无 |
| 正常joint执行 | 2,506,240 | 10 | 476 | 20 |
| 崩溃前已提交前缀 | 1,271,296 | 4 | 284 | 7 |
| fresh恢复后缀 | 1,234,944 | 6 | 192 | 13 |
| 合计 | 7,518,720 | 30 | 1,428 | 40 |

三份完整物理路径合计156,864 B逻辑输出。直接参考路径不经过owner；正常和恢复路径的20次实际根调用逐次观测到全部成员pending、整个batch预扣及准确余额。8个协调round内共有10个model动作，不能等同于单动作NDU的8个时隙。

## 提交、崩溃与恢复

崩溃发生在capture-round-01事务提交后、bridge返回前，真实exit76。DB已round2/p=[2,2]，本地controller仍round1/pending=true，没有外部Tensor snapshot。三个PID分别为3022043、3022050、3022057。fresh进程仅用已提交DB和九份非raw文件，image/video原始输入实际不存在，raw loader调用均0。

全体controller/image/video在一次恢复中epoch变为1；revision、已提交state摘要和余额保持。恢复后只新增13次owner操作。两份outbox的重复读取不新增模型/预算费用，本地ack第一次成功、第二次不再修改；回收18,578 B序列化outbox，67,543 B snapshot保持。这不构成外部送达确认。

原资格在真实Tensor上断言两个model payload和后缀emission bitwise相等；五项原模型参考误差全0。本独审核其完整公开证据和冻结源码，没有私有PT的第二次数值复算。公开规范化controller相等；原始controller字节不主张相等。

## 不利结果与未测量范围

当前OOD图片重建MSE为0.033012849243057585，直接复制输入MSE为0。复制动作新增神经调用和dense MAC均0，既有模型执行费用仍完整保留。本次没有未来video目标评分，也没有语义对齐分数、NDU最优性或训练收益结论。text和speech仍不可用于这个共同capture请求。

## 身份、资源和失败历史

公开ZIP93成员、4个新结果Tensor、2份owner DB、11个原输入与9个fresh非raw副本均完成CRC、字节SHA及原件核对。41科学源和56完整包项before/after一致。交付为四ZIP加manifest，共1,481,700 B；私有原件未公开。

唯一ROG科学job为1a2c4f5c71a-49c7-1c890，authoritative succeeded/0。科学entry2.971497225s、supervisor4.430474264s、driver到manifest前4.758346029s分列。实际1CPU、Torch1/interop1、逐进程AS16GiB；H请求2GiB与cgroup当前memory.max观察分列，原记录的aggregate_enforcement_established=false保持。整树ECHILD门通过后才读取日志/hash/归档。

首次collector把fresh输入中的两份旧checkpoint也算进“新结果Tensor”，断言失败；更正只修分类，全部原字节不变。独审V1也保留：它错误假设terminal readout为succeeded、以及读取了不存在的provided_input_before。独审V2按实际停止语义和原input_before字段修复，科学源码/阈值/结果均未改变。原collector历史包含launch元信息，公开发布应使用同目录安全投影，原件只公布身份。
