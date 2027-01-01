# WSP compiler 有限组件：保存证据独立审查

## 判定与范围

PASS。原正常 Colab 执行已经完成并 COLLECTED，owned kernel/runtime 已 released；本次只读审查没有重新编译、前向、生成 oracle、训练、调用 RNG、SDK 或 H。

独立检查脚本 source/check_saved_once.py 只用标准库读取原归档和外部保存回执。冻结后唯一运行，外部 chunk b4c19d / exit 0；审查末 fsync 后约 0.1283 秒，工具整体等待 0.1813 秒。INDEPENDENT_ACTUAL_REVIEW.json 完整列出检查、原字身份及边界；本目录保留审查源码、冻结和原工具返回对象。

## 真正核过的保存证据

- 原 ZIP 102,401 B，SHA256 f144ba779d409ab75293460336d49d143457159890365e3d202080068cbf0a88；34 个成员、解压 790,924 B，全 CRC、33 个 manifest 成员和 24 个 source-freeze 成员逐字核对。
- 原作者模块匹配归档内已固定 commit 的原 SHA。严格版本与原版本恰为已声明五行修改；原 validator 不变。本审查未重新联网抓作者仓，因此不声称新增一次独立上游 Git 获取。
- 18 项选定 runtime 前后 SHA/大小完全一致；原实际哈希事件共 36 次、1,033,294,026 B。Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6。选定文件不是完整 loader/FENV 闭包，本审查没有重新读取云端库文件。
- 90 条 JSONL 原字完整：24 COMPILE、28 TORCH_FORWARD、12 NUMPY_FORWARD、26 ASSESSMENT，顺序与固定菜单完全一致。全部保存张量的 dtype、shape、原字 SHA 和 finite 状态、完整 state digest、结果聚合与原记录的关系均核对。
- 24 次编译的完整 Torch RNG 前后状态均不同，共 48 次状态观察。不能称为零 RNG，也不能把 24 个变化边界当成全部随机抽样次数。
- 门编辑恰为 4 个 F32 词及 4 个 F64 词；每侧只改首层 weight 的两个 flag 系数及两个 bias。编辑后的完整参数等于单独 M64 编译参考；两次完整还原快照与 M50 原快照逐字相等，还原输出也逐字相等。
- 4 个拼接 guard 结果为 2 接受、2 拒绝。拒绝后，实验另行调用原不安全拼接器保留反例；不能说拒绝案例从未调用任何原 splicer。原完整执行有 4 次 splice，12 批 NumPy/84 行；Torch 为 28 批/256 行。
- 正常 provider 三份原回执从 PLANNED、REMOTE_TERMINAL 到 COLLECTED，绑定一致，实际 submit 1 次，release 1 次，四项导出 hash 与本地原件一致。H 权威终态来自 Root 保留的公开观察，不冒称本审查新增查询 H。

## 阳性与阴性结果同时保留

| 固定病例 | 保存结果 |
|---|---|
| CSE 原实现 | F32 对目标逐次舍入参考 5/8 不同；F64 6/8 不同 |
| CSE strict | 对目标参考均 0/8 不同；但 F32 的 x=1 仍与实数参考不同，不能声明全域实数等价 |
| 小系数 | 原实现每 dtype 6/7 不同；strict 0/7 |
| 右侧 tiny max 常数 | 原实现每 dtype 5/7 不同；strict 0/7；左侧仅有源码论证，没有新增执行病例 |
| > / >= 分支 | 两 dtype、两关系均保留 3/7 近阈值反例；声明的 4 个有 margin 点匹配 |
| M50→M64 门编辑 | M50 在其声明输入域内匹配；±60 泄漏属于调用方超域。8 词总编辑覆盖新固定域，无 fit |
| 拼接隔离 | 两个零 patch 反例确实改变原函数；两个隔离/补层例在固定面板相加成立；guard 保留相应拒绝 |

以上 mismatch 是对已经保存的参考向量和输出字节作重新计数，未执行新 oracle 或模型。guard 的一般论证是受限实数隔离条件，不是全域 F32 位等价。两个模型全还原是合成实例的保存快照证据，不是一次新的 HIA live transaction 或生产回滚测试。

## 计时和主张边界

原 RESULT 的 wall 8.5467 秒、CPU 5.8950 秒是写最终归档之前的前缀；summary 为 8.5940/5.9263 秒，最后 fsync 后 stdout 为 8.5980 秒。它们重叠，不能相加。RSS 峰值 250,912,768 B。正常云分配、准备、传输的总成本没有在这个数字中完整测量。

这项有限公开合成组件证明了指定编译缺陷、五行修正范围、精确门词编辑、有限还原及隔离反例。它没有复现完整作者 benchmark 或 GPT 自动电路发现流程，没有增加 Pocket checkpoint 质量证据，没有梯度训练对照，更不证明 HeptaTrader 金融收益或端到端 NDU 闭合。

公开目录保留原 34 个公开合成成员、公开外部观察、summary/log 与本审查。含 provider endpoint/session 等信息的三个原 CLI 回执只保存在完整私有 Library 包，未写入公开 Git。

