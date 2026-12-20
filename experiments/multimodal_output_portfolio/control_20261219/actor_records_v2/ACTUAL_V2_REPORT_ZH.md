# 当前接受模型的实际 F32 actor 记录核验

按冻结源码 `e44f174c361a94be7a988c047c8c46f9998e2250` 完成一次完整检查，结果 **PASS**。实际对象为 checkpoint `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8` / functional `c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1`。

原 59 文件失败前缀和 44 文件恢复包全部原件身份核对通过；训练使用原 candidate 八树，开发使用独立恢复 retained 八树。16 树、144 个真实 F32 policy 节点、1,168 个叶路径、1,216 个媒体发生均完成检查。完整 checkpoint 原字身份、真实持久文本路由、原 F32 概率的精确有理归一化、独立 Hamilton 重算、所有叶整数质量、媒体片段摘要、给定保存评分下的 reward/fee/Q32 舍入，以及事先冻结的必要支持与费用界均通过。

## 对下一步训练直接有用的发现

| 观察 | 实际结果 |
| --- | --- |
| 最大实际概率词比值 | `29895894 / 9303241`，严格小于 21 |
| 最大动作 count | 6，满足必要上界 10 |
| 实际 count 模式 | 141 节点为 `[3,2,2,3,6]`；3 节点为 `[3,2,3,2,6]` |
| 完全相同 actor 输入的一致性 | 80 个不同输入，64 个重复输入组；同输入原输出相同 |
| bonus 入选/未入选余数间隔为零 | 3 个节点，完整原记录保留 |

大多数节点的整数分配相同，说明下一步应直接研究实际离散 law 的条件化分配，而不是把连续 softmax 的微小变化当成已改变执行策略。三个余数并列点也表明当前起点并不全部位于严格 Hamilton 面内部；有限边界提案必须处理原索引破平局并重新执行实际 F32 actor。

这些是保存记录的核验与诊断。本轮模型 forward、target scorer、训练更新、媒体生成调用均为 **0**；没有重新做 32floor 接受决定，也没有证明全域 F32 actor 误差或共享 115 参数的全局可实现性。

## 执行与字节绑定

Colab/Kaggle 的既有可用性问题和另一项远程准备未知任务已记录；本记录审计此前未发起任何远程准备或科学任务，因此在本地已有两包上执行了唯一一次标准库 CPU 检查。原远程任务身份未取消、重建或替换。

固定 launcher 提交为 `7bb69905a27da465600e3db5d1d2a17feede03f2`。开始时间为 2026-12-20 00:33:12 UTC。科学脚本 wall `13.480478254` 秒、CPU `5.263980002` 秒；外层 wall `16.398622898` 秒，exit 0，子进程峰值 RSS 80,424 KiB。实际限制为地址空间 2,147,483,648 B、CPU 时间 soft/hard 60/61 秒、单核 affinity、外层 wall 75 秒；这不是远程 cgroup 配额。

科学脚本的 `frozen_commit_locally_verified=false` 保持其原义：它自身只记录摘要。外部 launcher 在运行前对五份文件逐字节 `git show` 核同，并在运行后确认未变，见 `../runtime_observations/actor_records_v2/SOURCE_BINDING.json` 与进程回执。两层证据不互相改写。

`actual_local_v2/RESULT_V2.json` 的 SHA256 为 `f4fe70ca4ac4b4c237bbb5955a034cd6f4756e350a6c16a132f54729a81c481b`。全部 144 行 `CURRENT_NODES_V2.jsonl` 的 SHA256 为 `fc5a16de1307b7104f7645aeed875a8c19947077e28c5120c24225b14439982d`；Git 以同名 `.gz` 无损保存，解压即得原 JSONL 字节。压缩身份及大小见 `ARTIFACT_RECEPTION.json`。
