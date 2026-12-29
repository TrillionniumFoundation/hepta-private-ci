# 共享 z/α encoder：完整原始训练结果

固定 80 参数共享网络，两 seed、四臂、每臂四步；事件 law、价格、时钟和风险参数保持原冻结值。原 H 执行 exit 0，143 项既定检查通过，实际完成 32 更新、68 custom forward、32 backward 和 136 次控制求解。原脚本包含的求解内部调用计数保存在 ROOT_ACTUAL_REVIEW.json；这些计数不等同端到端硬件成本。

| seed | arm | train gain | eval gain |
|---|---|---:|---:|
| 34101 | joint | 0.004003216466313464 | 0.0030476977272366756 |
| 34101 | z_path_only | 0.00389338858769539 | 0.0029551756794210515 |
| 34101 | alpha_path_only | 0.00011153980841133171 | 0.00009456646588440476 |
| 34101 | omitted_denominator | 0.004713391450381521 | 0.0036486521320261422 |
| 34102 | joint | 0.003983307019218119 | 0.003921274518701445 |
| 34102 | z_path_only | 0.003965388525840108 | 0.003911282600559451 |
| 34102 | alpha_path_only | 0.000019458740719791034 | 0.0000117331017974176 |
| 34102 | omitted_denominator | 0.004124358651125815 | 0.004006453144378586 |

两个 seed 上 omitted_denominator 的原最终 train/eval 均高于 joint。全部负排序保留。相同 LR=0.25 下，两个初始更新的实际长度不同；[保存梯度分析](../shared_encoder_saved_gradient_v1/ANALYSIS_ZH.md)给出同点尺度与方向分解，未以跨参数点比较替代同点导数检查。

RESULT.original.json 是完整原 RESULT 文本记录：text 字段恢复全部 573,706 字节，original_utf8_pin 保存原 SHA256。OWNER_STDOUT.original.txt 保存完整 187,150 字节原输出，由原 12 页 bytes_hex 连续拼接并校验，stderr 为 0。完整 334 份科学原件的 XZ 与成员核对结果在配套 Library 包中；10 份原权重二进制共 6,400 字节。

此实验的 eval 是预声明公开 context，未用于 optimizer 梯度，不是新的外部留出集。zero-service 在原两日期上运行，不能当作即时 STOP。原有限 FD 检查与本次保存数据分析尚未补齐训练证明所需的所有机器误差项，也未绑定自然生成质量。
