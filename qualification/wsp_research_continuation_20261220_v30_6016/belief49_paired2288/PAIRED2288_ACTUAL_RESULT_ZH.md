# 固定 B49 候选的共同平台 2288 保护门：实际负结果

## 结论

固定候选 b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb 在原 SAME50 保持 50/50；完整原 2288 目标却从 BP4 的 2267/2288 降到 2186/2288。五行得到修复，86 行由原本正确变为不符合冻结目标，共91行动作改变，另有16行两者均不符合目标。候选没有通过全量保护门，不采纳、不部署。

唯一准入的科学执行正常退出0，全部计数、输入/源码SHA、原R4和非B原字门通过；科学状态是 PAIRED2288_COMPLETED_WITH_TARGET_FAILURES。没有因该负结果运行第二平台、重跑、改候选或额外训练/DP。

| 冻结集合 | 行数 | BP4正确 | B49正确 | 修复 | 回退 | 动作改变 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 全部原保护集 | 2288 | 2267 | 2186 | 5 | 86 | 91 |
| design161 | 1387 | 1386 | 1346 | 0 | 40 | 40 |
| historical Fresh128 | 901 | 881 | 840 | 5 | 46 | 51 |
| 原SAME50 | 50 | 46 | 50 | 4 | 0 | 4 |

五个修复位置：1469、2117、2203、2263、2277。86个回退和全部失败位置在原 RESULT.json 中完整列出。SAME50 是前两域的固定子集，不能与它们相加；901行来自历史已曝光 Fresh128，不是新未见集或新OOS。

## 实际计算

从冻结2288×85 X85出发，逐行计算 BP4.w1@x+b1 及 tanh。两个checkpoint第一层全字相同，每行只计算一次共用H；随后先BP4再候选，按原逐行W2@H+b2、clip(-700,700)、exp、sigmoid与双terminal计算。保留原合法动作集合及最小索引打平规则。

完成2288次共用body GEMV、2288次tanh（109824分量）、4576次head/clip/exp/sigmoid、9152个terminal表达式、4576行argmax。每个模型7582个argmax内部比较及7582个独立target比较；4520个F32→F64实际存储字核验；全196原R4门一次。CALL_JOURNAL.bin 保留86944个8字节意图/返回事件。

0 raw-world represent、0 public43、0新标签/世界/候选、0 LP、0 backward/optimizer、0 DP。这里只验证保存X85后的85→48→4神经前向，未重算原世界的表示或价值算子。
## 原字与平台

BP4 SHA为1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134。候选只改B49；Q147、W1/b1及其它checkpoint字节不变。两模型全部2288行的Q0..3共9152个F64字相同。全196到R的距离平方为653841012268334516341/295147905179352825856<16。

当前重算H48与先前CURRENT_H48的109824个字相同，完整SHA09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f；没有替换旧LP的其它H。当前profile与旧baseline50相同，与Colab候选50不同。原SAME50基线300个Q字全同；候选与此前Colab50仅1401的两个terminal字不同，该行动作和目标仍通过。全部字差标记保留。

本地实际环境CPython3.12.16、NumPy2.3.5、OpenBLAS0.3.30/SkylakeX、单线程/单affinity/FE_TONEAREST；完整profile前后SHA相同，所有实际数值库image SHA保留。未宣称全域subnormal控制或任意候选FP证明。

Colab正式private-input接口存在，输入大小也合格；本次有界本地合同基于当前private-stage缺乏本轮完整成功资格且观测修复并行。此独立配对key从未云分派；原两个unknown身份未碰，不能记为Colab成功或unknown换venue重试。

## 实际资源与终态

worker CPU1.638183319秒、wall2.404445341999235秒、maxrss54868KiB；父封套wall2.9601226129998395秒。父RUSAGE_CHILDREN差额2.061588秒只记回收子进程成本，不伪称硬aggregate配额。child exit0/stopped=true/timed_out=false/error=null，stdout726B、stderr0B。

子进程在源码导入前施加CPU45/46秒、wall60秒、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、affinity1、nice15；父封套另限CPU10/11、AS512MiB。内部39CPU/49wall未触发。工具session56622及原终态保留。

v1嵌入BOOTSTRAP转义错误仅静态compile发现，0科学；v2只改raw三引号，静态通过后root批准唯一执行。v1/差异/静态审阅/root admission完整保存。

## 证据与边界

RESULT.json 13587B SHA e8f808cfe34af37bc36e46e8b8d866babca27aa0cb25f80efbcdeaab7396b062。
SUPERVISOR_RESULT.json 8756B SHA 9328068c6feb3d39c6a3ac86e43f6386feccb4a3f499e01848c757c7b88fe4d9。
OUTPUTS.zip 2228767B SHA 01dd641a123e1fcccebd6bed6d0e9d4c188f2dcd682adeed583d4c018c778104，29件原字核验。

该结果证明这个固定候选未通过全保护，不能推出所有B49编辑均不可行，也不能把冻结标签回退直接换算为NDU价值损失。Belief/Reset可能改变law/价值算子；即使动作相同，也不可自动继承NDU。当前无新DP/OOS/部署资格。

下一准备为原SAME50加全部BP4当前正确状态的动作保护，仍固定原B49/非B字/原R4/编辑盒；匹配训练采用相同合同。这里只保存结果和准备后续，没有另一次规划、模型或训练执行。
