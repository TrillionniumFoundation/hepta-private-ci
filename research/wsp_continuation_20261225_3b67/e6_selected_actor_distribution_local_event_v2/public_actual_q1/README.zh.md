# 实际 Actor 动作到独立完整分布：128 世界资格通过

这次资格在已经曝光的128个TRAIN世界上，读取此前FullActor真实返回并封存的动作，重新做128次独立根分布传播。每个世界的完整联合(loss,calls) PMF与原signed-event选中位置的分布严格相等；世界等权混合后的mean、CVaR风险、逻辑calls和J也与先前已选择cell严格相等。该结果闭合了事件算法→机器实际动作→独立完整分布这一条语义链。

这不是新的神经网络forward，也不是新的留出质量检验。候选在本次运行前已冻结，本次没有重新选择、训练、拟合、生成世界、调用TEST或修改checkpoint。production_eligible=false、decision=null保持。原固定TRAIN上的收益与预算结论继承原研究范围，不能据此推成真实交易收益或泛化效果。

## 实际调用和保存工件

| 项目 | 实际数目 |
|---|---:|
| 独立根传播 attempts / returns | 128 / 128 |
| 保存的完整根PMF | 128 |
| 消费已存FullActor动作行 | 1386 |
| 相对原动作发生变化的已存行 | 160 |
| 恢复物理状态 / augmented状态 | 57635 / 60984 |
| 新模型 / Actor forward / TEST / fit / tiny | 全部0 |

`run_q1`私有原件共131文件306396B，包含128个world gzip、POOLED_RESULT、RESULT及artifact manifest；全文件集合、每件SHA及闭目录大小已回读。完整原件、142输入的原字节、原控制及失败历史保留在独立私有归档。公开PUBLIC_RESULT是明确派生摘要，原RESULT未被修改或重新序列化后冒充原件。

## 选定分布的保存值

下表只将已保存精确分数字符串转换为显示小数，没有重算PMF。PUBLIC_RESULT保留这些精确分数字符串；原verifier对四指标采用Fraction严格相等门。

| 指标 | 显示近似 |
|---|---:|
| mean | 0.22142014796849999 |
| risk | 1.1976492880722762 |
| calls | 5.3088078994731545 |
| J | -0.13108025304430063 |

## 运行边界与成本

唯一原本地exec session为25070，原终态exit0、stderr0；inner CPU4.24061309秒 / wall4.560862769998494秒，outer CPU4.843717043秒 / wall5.209960008993221秒。inner计时与alarm不覆盖最后序列化；outer包含解释器环境清单等工作，外部75秒timeout约束保留。没有把传输/早先Actor/事件/阈值/选择成本计成零，也没有与训练作此处的新耗时比较。

实际科学入口151项source/input前后相同，完整1050项stdlib、51976669B前后相同；/usr/bin/timeout47984B的SHA和文件版本亦前后一致。143份原FullActor输出的完整性另由已批准的metadata-only复制器核对，之后132角色小包原字回收；连同10旧原件，本次科学请求共142输入3428946B。

## 公开来源与历史冻结

RUN.py和六core保持实际执行的原字节，未作路径或算术投影。FREEZE.original.json与PROTOCOL_PREPARED.json是执行前的历史冻结：其source-only/null-input状态保留原貌，当前完成事实以PUBLIC_RESULT和原结果pin为准。旧12调用tiny只继承既有资格，未再执行。

固定绝对本地路径的RUN_ONCE.py、实际请求、全部输入与输出原件留私有归档；公开仅保留其SHA/结果。原FREEZE列出的26项中，20项公开原字节，6项含私有路径的文件保留private。SOURCE_PUBLICATION_IDENTITY.json明确逐项对应，不把公开子集说成完整私有运行目录，也不声称已在其它环境复现。
