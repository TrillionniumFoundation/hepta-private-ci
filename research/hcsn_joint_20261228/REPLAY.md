# 联合实验的复算与调用边界

运行环境为 Linux x86-64、Python 3.12、NumPy 2.3.5、仓库已有 HIA 编译模块。需能按原有模块名导入 [四路共享实验](../hcsn_route_20261228/README_ZH.md)、两版 HAR、BANKING77、retain 和 device_readout。请从本目录运行。REPO 为工程根，HIA 为包含 hepta 的导入目录。MODELS 指三档模型清单与权重分块的上级目录。DRIVES 指三档 body.json 和 factors.npy 的上级目录。BANK 含 banking_data 和 patch。OLD 含 UCI HAR 的 test 子目录，NEW 含 train 子目录。两个 HAR 根目录可以相同。

```bash
export PYTHONPATH="$REPO:$HIA"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m unittest -v test_joint
python -B replay.py "$MODELS" "$DRIVES" "$BANK" "$OLD" "$NEW" > local-results.jsonl
python -B compare.py results local-results.jsonl
python -B stress.py "$MODELS" "$DRIVES" "$BANK/patch" > local-stress.jsonl
python -B compare.py stress local-stress.jsonl
python -B exact.py "$MODELS" "$DRIVES" "$BANK/patch" > local-exact.jsonl
python -B compare.py exact local-exact.jsonl
```

第一项仅使用公开代码和结果文件。其余命令涉及实物。compare.py 只排除墙钟时间，检查所有非计时字段。数值库、BLAS 批次策略和编译器变化可能导致浮点字节及编译摘要不同。请单独解释这些差异，不能修改绑定的输入和容限使比较通过。三条实物命令还可用 `--size 0.1B` 等单档复算，比较器要求三档完整结果。

## 模块

- joint.py 构造首层与 80 个键，加载原 HIA 外积内核，读写三来源 Q40 及 F32 行。调用者必须串行运行。写入需给当前代数，三来源各自只保留最近一次可撤销记录。没有并发、落盘事务、长期日志或身份授权。
- replay.py 独立使用原字典检查实际物理响应，不把字典当作模型读路径。单次读取既校验源值，也计算合并后的空、唯一值、冲突三种结论。每个检查点从头重建 Q40 整数字段。
- control.py 用同批次计算原始、精确、折叠、直接替换与混合误用五种控制路径。每个时间点都带有当前真实的首层写入状态。其余矩阵在模型中逐层读取，重用相同的七头定义。
- stress.py 仅重放仓库先前封存的 234 个双通道费用样本和原始 CPU 响应。其合成同伴通道属于压力输入，不用于评价语义能力。
- exact.py 是保留原首层计算的参考接口。joint_batch 接受内部已验证的批次、时间、D 三维 Q24 数组。每批最多含 192 个事件。通过原模型 forward 在同一时间轴上携带双状态，返回三路分类整数分数、旧记忆级、三个动态来源状态、隐藏向量、七头及终态。跨批调用时由上层维护每个流独立的状态和版本，并将终态明确传回。接口不接受原始网络请求，不校验外部身份，不触发下单、执行动作或自我更新。
- test_joint.py 校验公开工件、原协议重算、字节复原、覆盖、控制和压力反例。compare.py 用于完整复算后比较非计时字段。

单独投影的控制补偿数据只服务 Q24 舍入恢复，不能用于携带预测、标签或控制权限。此联合载荷布局与四路实验不同，不能混用其未分版本的解码器。入口应在完成任务类型、姿态信号、业务域与授权检查后才使用该内部表示。此前四路实验已经发现不具备可信来源的范围内域外输入仍可能被误接，本轮未把这个问题记为解决。
