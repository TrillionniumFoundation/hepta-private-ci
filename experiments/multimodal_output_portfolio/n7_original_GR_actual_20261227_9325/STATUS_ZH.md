# 原 N7 G/R 已实际完成，T 尚未开放

这是 original fixed-four-arm N7 的实际 generation 与独立全读回证据，沿用独立 v3 I/O 恢复 profile；不是新 joint/Direct 候选的完成声明。

G job 1a2b8cc57d2-49c7-9bc exit0、stdout267 B/stderr0 B，35 phases、735 named calls（public119+generation616）、28 bundles/112 hard payloads。science archive874957650 B SHA ede41ad013c43ca22b71d4e51e06de7e336ba6d60e08e296bd2208a6b3502e97；controls2359400 B SHA515c69f6525463e138508c6d715b2add1ba48945d030b4cf84291f53f82b79b8。科学body wall100.86581102688797秒，不是上限代实测。

R job1a2b8d2092f-49c7-a1f exit0、stdout264 B/stderr0 B，全部112 hard payload、全部typed return、完整源和两archives SHA/CRC/EOF独立通过。science303367 B SHAea827bfc7041d04e32dd4ecb6111287daa1e9c22db8f6c3d8f31e2fe03d34452；controls2328936 B SHA1257dc910cf0129bd7b456977a53304e424ccc1dffcb1b582e5c04c862748ecb。

最终正常作业1a2b8d617b9-49c7-a54再入验两完整normal及档案，输出RESULT36581 B SHA9b364818f03f23a252d9542d9b004575ff6b2378ce8481843900790af5623045，明确T屏障。三个正常作业均没有自动重试或超时。

原四臂是固定 baseline mask0、shared mask9、Direct mask9、预选shared mask9（重复臂保留）。本轮没有重新选择，没有动态policy或physics/native运行，没有新encoder或目标调用。G/R成功不代表目标评价成功。

T仍须等待另立new7 profile的joint24+Direct16真生成/独立读回，以及T前冻结独审的评分源码。原G/R源码、选择与目标锁定次序不更改。完整原档保留ROG；本公开小包只附准确pins、完整normal与必要小证据，无私有target body。
