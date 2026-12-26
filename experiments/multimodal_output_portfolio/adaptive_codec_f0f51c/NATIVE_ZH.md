# 从真实四模态检查点到主线 Rust 的冷重放

从 6 个训练好的带反馈 QVI 检查点装载参数，真实进程逐案重启。用 [主线 QVI](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) 实现边界、质量和等待队列的完整演化，训练后的 stem、初始偏置增量、反馈投影、动作掩码和选择头由 [小型 Rust 驱动](replay.rs) 实现。输入只含模型参数、冻结的受损输入向量和四个已产生的反馈向量。

在 [96 个案例](native_v1.json) 中，根与四个后继共 480 个决策完全一致。192,000 个状态坐标最大绝对差 3.61e-16 以内，2,016 个合法动作 logit 的最大绝对差 1.34e-15 以内。最小前两名差为 2.52 以上，五个错误输入均被拒绝。96 个实际贪心选择均为先文字后停止。384 份已存文件与所选模态对应的已存产物或原输入逐字节相同。生成和评分用的目标读取计数在该重放程序中为 0。

这项检查跨越了独立进程和两套数值实现。它读取历史参数与专家产物，不会启动普通 Agentd，也未以 Rust 重新生成媒体。四个候选反馈都已备好，重放耗时含 96 次进程调用，不能代表单条在线生成开销。重放结果的 SHA256 为 `55a157d608e15129de445a060bd340e1662a93df2b97d28e87bd7d58820a8a66`，ROG 作业 `1a2afe3097b-d253-2af66` 成功退出。

## 复算

在该目录使用固定上游对象，按实际机器配置好 Python 环境。ROG 使用 rustc 1.100.0，主线物理源码 SHA256 为 `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28`。原独立驱动源码在仓库格式化前为 `d8682d77bab5ceac1a68fb2f8e04d14c90bf09459da074fcb411e12364958c44`，格式化只拆分并排列了两个 use 导入行。原始两行为 `use hcsn_qvi::{CELLS, LOW, Model, PARAMETERS, SPAN, State};` 和 `use std::io::{self, Read, Write};`。本次执行记录保留原二进制身份。

```sh
rustc --edition=2024 --crate-type=rlib --crate-name=hcsn_qvi -O ../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs -o libhcsn_qvi.rlib
rustc --edition=2024 --extern hcsn_qvi=libhcsn_qvi.rlib -O replay.rs -o replay
python3 bundle.py verify_native /tmp/native1.py
python3 /tmp/native1.py BANK_DIR RUN_DIR ./replay /tmp/new_native_report.json
```

重建的 Python 捆绑摘要应为 `d10801f8750015b085f4d2d57b9cbc209d26cd6e1653eded5bdf653d49c5f1ea`。运行报告含实际时间，不能使用整份报告的字节相等代替逐项验收。
