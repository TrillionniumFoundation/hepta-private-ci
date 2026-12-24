# a719 完整模型运行：实际失败与全部原件

同一 qiqian 账户的 T4 任务 a719f37d-769b-4797-add2-7696e307ca72 已实际执行一次。
科学进程 exit1 并停止；控制进程 exit0 只表示控制调用正常返回。资源正常 release 一次。
源码固定 c2d8f18d，payload 固定 a31367b1，代码SHA与阶段原终态见 ACTUAL_EXECUTION.json。

## 全部原始证据

archive/parts 保存原 ndu_full_evidence.tar.xz 的20个完整分块。
运行 python archive/REASSEMBLE.py <新目标路径> 可恢复原3,782,192B归档；全归档SHA为 b7117d23a90c39e7498bfbb37542f97857faa623bd6fea0c4f7bfbef54220cc7。
原归档包含321件、25,847,174B，全部原件均保留；两个完整manifest和额外独立身份表可直接阅读。
逐件隐私范围核对见 publication_review，原H调用的会话字段及私有审阅回包不在此科学归档。
本分块转存及保存结果核验均未重跑模型或云任务。

## 实际首错

imports.maps.rejection.json 记录第16行：205600000-205800000 rw-s 00000000 00:01 9 /dev/zero (deleted)。
完整348,025B的原maps在归档中；根独立完整读取得到2,315行，5条deleted全为同类共享非执行映射。
原规则拒绝了该行；模块循环已结束，随后在 maps_parse 失败。原运行没有map_files/smaps，不追认其实际backing来源。
旧deleted分类正在独立新源码中修订；该失败保持原判定与全部原件。

模型构造、四shard加载、READY和真实文本均未到达；actual_requests、actual_backbone_forwards仍null。
frontend_calls、neural_calls_before_ready、optimizer_updates和weight_files_written为0。
此前3次rapidfuzz native检查与CUDA初始化已发生，不能写成零native执行。
来源闭包观察111个分发、6,311个文件，199次HTTP、2,757,541,691 wire bytes；这与模型计算分别计量。

## 原失败及保存检查器

初次三个artifact fetch因本地目标父目录不存在而exit2；修复目录后取得同一已保留artifact并核SHA，原三失败保留。
首次独立比较器actual1，原因是把带members/allmembers_verified额外键的archive记录与纯identity字典作完全相等比较。
后继保存结果核验actual0，两个manifest逐项相符；不重解包、不重新科学执行、不更改原结果。
完整比较器失败与新核验结果均在 saved_review；真实退出、输出完整持久与双EOF投影在 ACTUAL_EXECUTION.json。
