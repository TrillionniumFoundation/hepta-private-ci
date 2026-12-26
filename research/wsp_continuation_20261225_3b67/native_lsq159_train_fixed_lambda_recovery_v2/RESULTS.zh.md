# 实际 TRAIN Gram：一次原生 fixed-λ LDL159 与精确数值准入

本轮取得一个真实 owned HIA 数值结果：固定训练 Gram、RHS 与原宿主已选 λ，原生 LDL159 返回 1272 字节残差参数 δ，随后独立 Fraction 检查通过 SPD、原球预算及残差/KKT gap。结论是数值提议通过，不是模型质量、NDU 收益或生产采纳通过。

## 原字结果与数值含义

唯一 v2 作业 `1a2b081cb51-d253-2bf15` 的可信终态为 succeeded / exit 0，输出完整、耐久，终态发布已确认。原 RESULT.json 为 1433 B，SHA256 `991497f023cd2a2c58e7887f32a8f6b3e7a13429863f2baa4d099f5379ec8dbf`。原 2,551,067 B NUMERIC_RECEIPT.json 完整保存三块 SPD 分数证书和159个精确残差，其 SHA256 为 `2f7f6cf9c9e14c2f127e40846878159c2750c51aae0fe345ccdc4f950f69948f`。

PUBLIC_RESULT.json保留主要精确有理式与原件身份；DECIMAL_PROJECTION.json给出向外十进制区间。以下为便于阅读的近似值，精确结论以原分数为准。

| 项目 | 保存结果 |
|---|---:|
| 三块 Gram 的共同正定下界 m | 1/131072 |
| 原宿主选择、此次不修改的 λ | 0.002638877810567692 |
| 实际 δ 的 L2 范数 | 0.6290078693827812 |
| 原允许半径 R | 0.6290078693833516 |
| 精确 R²−‖δ‖² | 约 7.17641083513031×10⁻¹³，严格为正 |
| 精确残差平方 ‖(G+λI)δ−b‖² | 约 1.8519385×10⁻³³ |
| 已编译 F64 二次目标 f(δ) | 约 0.007066439602597373 |
| 对原159维球约束最优值的已证 gap 上界 | 约 1.893767131234294×10⁻¹⁵ |

正定证书核的是实际保存 F64 Gram 的精确有理值 G−mI。gap 使用原固定公式 λ(R²−‖δ‖²)+‖r‖²/(m+λ)，没有新增 ε 接受门，也没有把数值残差默认为零。reservation 仅是原搜索工作半径，不替代原 R 球门。

实际输出 δ 的 SHA256 为 `42cc317c62d0fc200f5966dd5c10e1189749f30ab8adfb966fc9afd8e036d929`。它是三行53维 residual 参数本身，没有再与父参数相加、归一化、缩放或转写模型。此后没有评估它的任务质量。

## 真实 owned 来源与清理

本次使用已合格原 kernel/image/context；先从关闭的原 symbolic qualification archive 复制全新隔离 service，再经正式工具采用同一数值核到研究 slot、取得 generation="1" 的实际租约、调用一次。原 intent/done、SQL、三个 buffer 及 metadata 均保存，未把旧 borrowed 资格伪装成 owned 调用。

实际返回 status=returned、values=[0]、termination_confirmed=true。独立数值回执为 NUMERIC_CERTIFIED_PROPOSAL，decision=null、adoption_authority=null。结束 owner 已关闭、active leases=0，全部原输入和数值工件的前后身份一致。输入 readbuf 68696字节不变；workspace 13144字节与输出1272字节分别绑定原回执。

执行计数：1次 owned invocation、1次 confirmed native return、1次 fixed-λ solve、1次数值回执；0次新 Core、compile/emit/evaluate、λ搜索、模型前向、backward、teacher、新训练阶段、PMF、TEST读取或模型参数写入。研究 kernel slot 的一次 adoption 不等于模型采纳。

## 首败及恢复边界

原 v1 作业 `1a2b077d2b3-d253-2bde5` 完整保留为 faulted / termination_confirmed=true。数值 checker 的 UNKNOWN 是未取得数值返回的分类，不覆盖外层已经确认的终止。原输入、workspace和output均与初始字节相同；实际 native 次数仍保留 null，未从空输出猜成0。

源级兼容性检查发现：父 RLIMIT_CPU=(45,50)，原 child 根据60000ms context 请求(60,60)，普通进程不能提高继承的 hard50。普通 owned service 丢弃了底层 child returncode与stderr摘要，所以这里没有虚构实际 traceback。

v2 原 RUN.py、数值 checker、原27输入以及 kernel/context 均原字未改，只将父 hard 提高到65以容纳原 child60；soft45、alarm60、外限75、H内存512MiB、AS1GiB和数学门不变，并使用新目录、owner、slot、session与key。原 q1 没有重开、覆盖或续跑；此次成功不是调 λ、调 ridge、扩大科学菜单或放松数值预算。

## 成本与未闭合事项

原 RESULT 写入前记录总 wall 3.0314611秒、coordinator CPU 2.6149899秒、已结束 child CPU 0.103563秒。owned调用 wall 0.2300676秒；独立精确数值回执 wall 1.4564172秒 / CPU 1.4539906秒；峰值RSS60116KiB。根代理同时报告另有4CPU SCAN任务，因此这些数值不作为隔离性能基准。

当前 λ 仍来自原 Python direct 的宿主谱分解/搜索。此次只关闭“真实固定λ原生解算+owned来源+独立数值准入”这一组件，不称全原生自主 trust-region 优化。原二次目标也不是端到端 NDU 保证；完整 HIA λ搜索、实际输出预算门、任务质量验证和模型事务采纳仍是独立工作。旧 D/A 候选和 TEST 均未修改或重开。

完整原始146成员归档及每成员SHA已在workspace与ROG持久保存，包含关闭后的原SQLite（无WAL/SHM）和全部长分数。公开投影不能单独替代私有训练数据和完整来源闭包复现实机。
