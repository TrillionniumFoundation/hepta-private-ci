# 完整 checkpoint 与恢复：独立静态审阅

## 1. 结论与源码身份

**结论：当前冻结版本在完整状态与恢复合同方面没有剩余静态阻断。** 本结论不代替执行器/事务的独立总审，也不是恢复试验已经通过。本次未 import 新 owner、未调用新 Stem.step、未生成新样本，没有提前运行协议的 116 次前向。

全文读取 codec.py、owner.py、PROTOCOL_ZH.md；复核冻结 ClockOrgan 的全部在线字段和 predict/observe/query 次序，以及 Stem 的 State 校验、读出路径和 runtime_id。worker/qualify 的完整故障执行审阅由另一独立 reviewer 负责；这里仅定位相关 restore 负例。

读取前后核对的绑定如下：

| 文件 | SHA256 |
|---|---|
| codec.py | 65515a971bd563464dc7f8d6d67802c736d56cc4c0ba58b38bb87dfe4e3502d4 |
| owner.py | f061127118793cd254640d148f9043218a48f548630502dfcdf6f24c0caaa79f |
| PROTOCOL_ZH.md | c796e4923b05664a8f3e924ceaa3abe2decfc642f6e2678f6488654772fab6d2 |

固定 ClockOrgan 源为 `8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6`。本审阅没有修改这些运行源码；修复由 writer 完成后再次读取。

## 2. 完整在线状态已覆盖

checkpoint 保存两 core 的完整 b/ready/theta、身份、cursor、时钟和 receipt；实际 margins、EWMA 及固定衰减；两 gate 的 log_weights、三专家损失与混合损失；12 个 HMM 的固定假设顺序、log_odds、log_weights、候选/混合损失和计数；last、total、closed、完整 pending，以及 12 方法的顶层累计损失。

保存实际对数权重和累计量，没有以显示权重或重算恒等式替代；不会因为显示权重下溢就丢掉专家历史。theta 虽未进入当前分类读出，仍是完整消费者状态。

decoder 检查 key 集、整数/布尔区别、shape、有限性、固定网格、EWMA 范围和 last/total 关系。core 调用原 Stem.validate_state，继承 `[-1e-12,1+1e-12]` 容差和 receipt 前沿；不通过裁剪或重贴 core_id 修补。

身份绑定 owner 源码、冻结 clock、NPZ、model/core/runtime。原 runtime_id 包括 NumPy 版本、机器架构、字节序和五份执行源码，不是全部 BLAS/libm/CPU 二进制指纹。协议只验证实际同环境的跨进程恢复，不推广到任意平台逐位一致。

## 3. phase 与原有锁定预测

已提交观测数为 n 时，READY/PENDING 的两 core cursor/time 为 n，CLOSED 为 n+1；HMM.observations 始终为 n。owner revision 分别为 2n、2n+1、2n+1，pending/closed 不可并存。数据库连续事件和最后事件 state SHA 还与 checkpoint 前沿交叉检查。

私有 pending 包含两 gate 的 experts/weights/mixture，HMM 的 prior_log_odds、两组 log-likelihood、mixture 及两个 mixture_log，以及全部公开概率。公开 forecast 回执另外持久保存，不能单独替代私有 pending。

恢复在浅复制的影子 organ 上作纯 predict 算术，比较整个私有 pending；不推进 core、不修改原 gate/HMM、不发布新对外预测。真正安装的是原存储 pending，数组从原保存值恢复，没有以影子值替换。因此是**零 core 前向的恢复验证**，不是零计算；NPZ 载入、解码、哈希、readout 和概率核验仍有成本。

## 4. 已发现并修复的状态缺口

首次静态审阅中的 margin 校验只有有限性检查。冻结版 `stored_state_margin` 已按原 Stem 的投影、RMS、gate、mix、残差、features、readout 次序从已存 b/theta 重建 margin；输入 x0 使用 last，closed 使用零 query，其余输入维度在本 profile 的投影恒为零。初始未关闭状态使用原规定的零 margin。这里没有推进 b/ready/theta，也没有用代数重排的 `6*c32*(b0-b1)` 冒充逐位相等。

顶层累计损失与两 gate 重复保存的 fast/slow/uniform 及 mixture 损失现在逐值核对。HMM 的 probability-domain 顶层累计值与 log-domain 内部累计值采用 `1e-10*max(1,n)` 容差；它是明确的诊断规则，**不是对所有允许计数的 IEEE 舍入误差证明**。仅复读上一轮已经完成的 768 条原始终端记录时，两 gate 重复字段有零项精确差异，HMM 两种累计路径的最大差为 `2.842170943040401e-14`。该补充核对没有调用 owner 或 Stem，也不代替新恢复测试。

计数达到 `MAX_OBSERVATIONS=2**52-2` 时，forecast 在持久写入前拒绝，仍可 terminal，避免写下无法 observe、又无法 query 的 pending。输入先创建自有数组副本再验证、哈希和消费，已修复等待事务锁期间调用者修改原数组所造成的别名风险。上述修复由 writer 完成，本审阅重新读取了最终代码。

## 5. 提交、回执与真实成本的边界

owner 在事务内读当前完整状态，计算后的新状态只保存在本地变量；state、revision、event 和确定性 receipt 一起提交，正常返回位于 commit 之后。seq/input 重复请求返回已保存回执；这不是重新推进 core。事务/竞争执行器的完整独立审阅及即将进行的真实故障测试分别承担其余检查，本节的静态判断不宣称故障试验已经通过。

checkpoint 中 `forward_calls=2*(n+closed)` 表示已提交语义链对应的调用数，不表示崩溃、回滚和重试消耗的全部物理工作。拟定 116 次前向的协议把 precommit 崩溃前已经返回、随后被回滚的两次 core 调用在数据库外另记；在本报告定稿时，这一新协议尚未执行。不能以恢复后较小的 committed frontier 抹去已耗成本。

precommit 失败应保留旧语义状态；commit 已成功而返回或连接随后失败时，新状态已经生效，应通过重放请求取回原 receipt。因此不承诺“任意异常均未改变状态”。SQLite WAL/FULL 的持久性仍取决于实际存储；在 `/dev/shm` 上的进程 SIGKILL/重启验证不等于断电或主机重启持久性验证，也没有敌手整库回滚保护。

## 6. 结论的适用范围

字段、身份、前沿和重复值校验能够拒绝所列无效状态；它们不证明任意外部构造且恰好通过检查的 checkpoint 都来自真实可达历史。可信写入路径、事件链和固定执行身份仍是合同前提。源文件身份和普通摘要也不是外部提交真实性或敌手抗篡改保证。

本方案没有允许跨 core/runtime 版本重贴身份恢复，没有引入设备权限，也没有把持久 gate/HMM 更新等同于权重自我学习或 RSI 完成。当前结论只允许在最终协议固定并由主任务授权后继续有限机械验证；实际恢复成功、并发去重、崩溃调用账和完整状态一致性须以随后原始收据单独报告。
