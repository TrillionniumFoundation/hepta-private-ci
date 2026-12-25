# 固定 dense/shared 六 fit 对照候选协议

状态：source-only，尚无冻结清单或运行授权。当前 A 组只有目标适配器、设计和本协议；训练、身份门、轨迹持久化及外层还要独立审阅。没有导入候选、读 NPZ、资格或模型运行。本方案不改变先前实际共享资格或任何旧训练结果。

## 唯一对象与先决条件

旧模型固定 `a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891`（9,383 B），原目标与优化参数另以旧 train/common/protocol 字节身份绑定。shared 核固定 `35d215c9ac2e8cd6e281423f05dc21f4cbcd16c59e7c2189616b136de508c148`，15 helper freeze `02a1b7ced37f204aef2627ef05e61d2c143fd94c25aed92ec019c81b64f5d766`，含 complete_diagnostics 的 R2 IMAGE import 修复。

运行前必须纯字节核对 `fa71c67c61f57515b15ff844db4c22d0ef4c49b4` 的共享资格全部27原件及两层清单，实际 DRIVER_WAIT/EXIT_RECEIPT 和上游权威工具终态。内层 manifest `f3c521bb620603b988027d80fdb1359622c40a2534688b537294070330bd7904`，外层 manifest `49b3186d2683d97627aca96ab3b4ae224d0baac7db54aef1be420b68b7de3511`。全部3 seed、324梯度、216差分、72,386,880前向MAC、0更新、身份首末相等、真实退出0及 ECHILD 都必须成立，不能只检查内部 passed。

仅既有七输入：train.npz、三个 generator、三个 actor，使用共享资格已固定的完整大小/SHA。只读 train.npz 的1,078行；不接受 validation/test 路径。运行环境固定 ROG 原隔离 CPython3.14.4、NumPy2.3.5、Torch2.14.0+cpu，实际解释器摘要 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`。线程2/interop1，确定性算法，CPU4GiB/200%/nice10；拟定科学窗口7200秒、上游7800秒，正式外层候选另审。

## 完整固定预算

六 fit 顺序为 `(1103,dense_joint),(1103,shared_joint),(2207,shared_joint),(2207,dense_joint),(3301,dense_joint),(3301,shared_joint)`。600步×64；三 seed 的 batch矩阵原样为 `default_rng(seed+1200000).integers(1078,size=(600,64))`，每 seed 两个 fit 共用同一矩阵，各自重新加载相同初值与空 Adam。

theta lr1e−4、phi lr1e−3，betas(.9,.999)、eps1e−8、weight_decay0、foreach/fused/amsgrad false；loss 永远是 `−mean(stochastic.utility)`。18张量全部训练，固定 mean/scale/cost buffers 不更新；每步18个梯度非 None/有限、Adam step 等于全局本 fit step。全树下缺梯度是失败，不把它填零掩盖图断链。

每 fit 初末全训练集各1次、batch64；总12诊断、204诊断batch、3,600更新batch。固定训练前向92,167,372,800 MAC、诊断5,174,813,952 MAC，合计97,342,186,752；均须以已返回调用逐项验证，反向MAC明确未知。600最终checkpoint固定，无额外warmup、参数搜索、最佳checkpoint或新采样臂。

## 前向语义与失败

dense 一次调用旧模型 objective，捕获 tree/actions/leaf reward，无额外模型前向。generator Linear 在返回时逐次记账；旧 actor 方法完整返回后依据其已冻结三段 dot 记录三项。若该组中途异常，保留全部尝试，并明确组内哪些 dot 已实际完成未单独分辨，不冒称失败时仍有完整成本。

shared 一次调用冻结 shared_complete。相同320历史与120 actor状态保留；辅助 H/TV/lower/greedy 不进入 loss。shared 的辅助算术和检查开销、dense 的观察与辅助值开销都计入前向时间。本对照不是剥离所有其他算术的单算子 microbenchmark。

合法概率非有限或为零、完整历史 underflow、未归一化、预算/返回MAC不符立即显式失败。不会 floor、改mask、归一化修补或改目标继续。排序或argmax有平局则如实记录最小 gap；本轮损失未对 greedy argmax 求导，不假设仅访问的 margin 能证明全参数邻域平滑。

## 轨迹、比较与真实时间

完整参数矩阵为 `(601,14471)`，完整损失梯度矩阵为 `(600,14471)`，float64；另存18张量边界/shape、每行SHA和实际有效行数。预分配/未写行不能当作完成更新。每step顺序记录 started→gradient_returned→optimizer_entered→optimizer_returned→trajectory_and_journal_durable；发生首失败保留参数、梯度、Adam、当前输出、部分调用、batch及阶段，不覆盖原件。

每fit保存原始batch、初末checkpoint、完整初末逐训练输入值、最终优化器、600日志、600×18 Adam时钟。参数/梯度轨迹约139 MB每fit，全部在ROG持久目录，按fit串行归档；本地只回收必要小件。科学输出目录必须全新，不能复用旧run、/tmp或用户工作目录。

只从保存轨迹逐seed/step/张量计算差，不增加模型调用。报告 exact byte equality、maxabs/L2、参考尺度、相对差、全部有符号差摘要。参数没有新的接受阈值；效用/梯度列出旧资格固定诊断带及每次超带事实，不能将其解释为600步误差保证。各轨迹的梯度差不是同点梯度检验。有限差异不触发自动重试；不等价和负值仍保存。

分别计完整fit wall/CPU、前向、反向、Adam、检查/摘要、轨迹/fsync、全训练诊断、最终哈希。时间和MAC不能混成一个成本；不因相同步数声称相同算力。根任务先协调本任务其他ROG CPU科学作业错开；若运行中存在重叠/干扰则保留事实，不能重跑挑选较快结果。

## 后续资格与发布边界

A组只能静态审阅；后续身份/轨迹/训练/外层源码也须发布前审阅，最终一个完整 SOURCE_FREEZE 绑定所有实际入口和依赖。源/输入首末相等、六fit真实执行与所有调用预算闭合才称执行完成；等价数值与吞吐结论独立报告。内部成功结果另需 parent真实wait和上游权威终态，首失败禁止改源自动补跑。本协议尚未授权六fit训练。
