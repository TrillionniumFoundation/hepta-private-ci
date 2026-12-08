# 正常 frozen-feature 子进程与冷恢复（PRETEST）

新增 `FrozenSoftwareFeatureProcessV1`，通过显式绝对 Python、完整原 assets/basis pin、完整 Python 依赖 source pins、明确 cpu/cuda 和 1..600s 预算构造。不会接受旧 readout/checkpoint/calibration。所有源在执行前逐字节回读并复制到新私有 attempt，Python 用 `-I -B` 和固定 bootstrap 只加载该已验证私有源码。

`execute_once` 只允许创建不存在的绝对 attempt，先持久保存完整 request/basis/assets/source-manifest/bootstrap，再启动一项真实两候选Qwen特征事务。输入为完整已冻结公共request文件；源代码不从目标任务或模型输出选择。实际PID、退出码/信号、preparation elapsed、process elapsed、全stdout/stderr SHA、deadline/output refusal全部保留。直接child在任一早退路径由RAII kill+wait回收，失败或不完整状态没有自动补发。

`recover_completed` 仅读同一原attempt，不读当前开发checkout、不spawn。它要求原私有源全部匹配配置、原bootstrap和请求保持原字节、原完整terminal成功且未超预算，再调用全source/tensor/cost解码。老源码或原件改动只拒绝，不改写原checkpoint或重新计算结果。

本阶段注册正常public host API；尚未运行Rust gate，也尚未执行任何合法模型请求。下一普通CLI命令将用真实新namespace调它并持久保存完整feature source/new authored root；新的native来源训练仍需后续独立Observer→Memory→Dataset/Replay/ModelUpdate门。当前绝不把参数初始化或features-only调用当作训练完成。
