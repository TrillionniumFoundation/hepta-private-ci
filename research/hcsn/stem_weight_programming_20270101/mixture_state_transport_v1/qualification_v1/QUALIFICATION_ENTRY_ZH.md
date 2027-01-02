# 纯 mixture 状态转运：有限资格入口

状态：源码、输入和协议已冻结；尚未导入模型、构造模型或执行前向。不得将此入口或先前的 128 / 4 次实验记成新资格结果。

## 固定来源与执行方式

生产源码固定为 `2004907ad3f061f9613e60d1edf00ca3111845e4`。原 13 个模型依赖字节不变，另锁定本次 Owner 和 transport，共 15 个源文件；全部实际 Git blob、字节数和 SHA256 见 SOURCE_LOCK.json。

在一个全新隔离目录放置本目录的四个冻结控制文件与 FREEZE.json。按 SOURCE_LOCK.json 的路径在 runtime/ 物化 15 原件。inputs/ 仅包含 PARENT.model.npz 和 BALANCED.model.npz。不得混入其它文件或软链接，不伪造 Git checkout 或实际 HEAD。

两个模型分别来自已发布谱编辑原归档中的 output/panel_parent.model.npz，以及已发布 mixture_witness_v2 原归档中的 output/balanced_transfer.model.npz。SOURCE_LOCK.json 记录两份归档及成员身份。当前隔离副本已逐字节核对，不重新生成权重。

独立审阅通过后，在 NumPy 2.3.5、同一机器算术环境中仅执行一次：

```sh
python qualify.py --freeze-sha256 f45cf7e57d79fc6575a2fcfb4d5794aaf54d8ff0d1e5891c27f97d3164615f8e
```

目录 attempt1 必须不存在。外层调用另保存实际起止时间、stdout、stderr 和进程退出码。任何失败都保留原件；不得删目录重跑或据结果改协议。本脚本先校验外部 freeze 哈希、全部控制文件、全部 15 源和 2 输入，再导入原模型。

## 数值与历史检查

17 次原始 Stem.step 分别是：父前缀 2，分裂后父与子各 1，原 replay 前缀 3，旧 lease 与两个新 lease 的共同 future0 各 1，关库重开后两个新 lease 的 future1 各 1，完整祖先 replay 5。新 transport 本身执行 0 次 step。观察包装只记录并调用原方法一次，不替换其数值结果。

真正 Owner.adopt 使用独立解析评价器：四个通道的目标由冻结父权重与预定 1/1024 转移定义，不从候选读取目标。损失与保留值由实际存储读出计算，额外共 14 次矩阵读出乘积。这里验证有限解析观测目标，不称用户任务收益。

完整 State 比较包括 core_id、游标、物理时间的 F64 表示、receipt 及其游标，以及 boundary、ready、memory 的 shape、dtype、全部字节。旧/新模型的共同潜状态比较明确排除各自 core_id；两个新 lease 和原 replay 则比较完整身份。

父分支在分裂后使用另一输入；daughter 后续还继续推进。祖先 replay 依赖固定 start_cursor 截断，因此不是仅在停止不动的父历史上做同一路径对照。

## 拒绝与边界

不相容 core、rates、config、encoder、backend、receipt 合同、contract、runtime，以及非法源 receipt 均在 0 次前向下检查。runtime 差异明确使用构造期故障注入，没有冒称另一真实运行时资格。

Owner 检查陈旧与 bool epoch、会话碰撞、SQLite 插入故障全五表回滚、状态摘要损坏、关闭源及撤销请求。撤销源在最后目标也已撤销的 fixture 上检查整条请求拒绝；这一项不单独证明源撤销 guard 的不可删除性。真实源码仍显式先校验源模型。

本轮模型 exact_receipt=False；保存并比较真实零 receipt 和 -1 游标，并拒绝非法非零值。它不建立非零 receipt 历史的正控制资格。

数据库冷重开在同一个 Python 进程、同一个冻结算术环境内完成。原 runtime_id 绑定五源码、NumPy 版本和机器信息，但没有完整绑定 BLAS / libm 二进制；本轮不推断跨构建运行时等价。

权重比较、状态复制、SQL 事务、解析评价及证据写盘都有实际成本。0 次 transport 前向不代表零时间、零资源、真实设备权限、完整 Workflow 恢复或普遍任务优势。

## 结果保全

attempt1 内保存完整 TRACE.jsonl、每个命名状态的原 encode_state NPZ、全部检查、实际评价、每次原始 step 输入和完整结果、最终数据库、来源前后快照和 RESULT.json。首次失败同样写入 RESULT 与可获得的前沿；外层 stdout / stderr 另保留。

STATIC_PRECHECK.json 仅记录 15 + 2 身份核对及 2 个 Python AST 解析，模型导入、模型构造、前向次数均为零。
