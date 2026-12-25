# 新后继调用入口：九门选择与显式外部来源

本包是源码，不是可派发冻结。固定旧24槽、原512训练输入、同96字候选、η=5、ε=1/512；不形成新候选，不重跑旧10槽，不读取USPS。

## 精确修改

- 原 e96_backtrack_runtime.run_trial 和原五门 assess 不改。endpoint_pass.py 仅把 StagedAcceptance 导入改为新增子类；原 cheap 三均值门决定是否运行CE的顺序保持。新子类复用本次实际512行，不额外exp/log。
- run_once.py 只把本次实际 gate.snapshot 的 before 传给新 execute 第四参数。没有新增runtime扫描、随机初始化或所有权协议。
- 新 prototype 把完整 History 对象先用 __new__ 保存在caller，再执行有IO的初始化；初始来源失败也能保留实际读取账。读已关闭旧10槽、三外部完整origin后，才生成 Search。
- 每个新槽仍走原 run_trial。原 SUMMARY/DECISION/TRIAL_RESULT 不改五门含义；SUMMARY另有四门证书，ROBUST_DECISION另存九门合取。只有原实际恢复、完整证据、九门全true才停止该seed。
- 旧10槽仍按原k-major/seed次序消费。最多14个从未物理运行的原槽；所有新增baseline均为显式external hit，没有新origin和失败后fallback。
- finally 保留旧模型/observer/梯度恢复与输入首末核。先保存HISTORY_RESULT，再保存SEARCH_RESULT，使history写失败也锁住search首错；任何不完整/未知都不能成为有限全拒绝。

## 费用和待闭合项

新 child arithmetic 每个有CE trial最多4117次Fraction、8192整数操作、12296整数检查；14个最多57638/114688/172144。此数不含原forward/CE、读取解压、父端重折叠，全部分列。

原2400s child、3000s outer、2GiB、CPU200、4GiB帽不变；成功不保证在帽内完成。contract、最终来源装配和针对新增来源/RNG/父子接口的有限资格仍须单独冻结并实际核验。旧缓存资格不自动覆盖本包。0本次模型、资格、H或Git执行。
