# 在干净目录重建正式 V2

REPLAY_FRESH.py 接受本目录的完整复现 ZIP 和一个不存在的输出目录，不依赖原 ROG 路径或额外仓库 checkout。

运行要求：Linux、Python 3.12 或更新版本、NumPy 2.3.5。Linux 要求来自原协议的进程信息记录。当前完整验收使用 Python 3.14.4 / NumPy 2.3.5。

~~~bash
python3 -B REPLAY_FRESH.py \
  --archive regularization_v2_reproduction_complete.zip \
  --output /absolute/path/to/new-study
~~~

输出目录必须不存在。脚本先核对已发布 ZIP SHA-256，仅从包内提取 141 份固定源码；随后使用原 run.py 的 initialize、fixture、fit、seal-fit、calibrate、confirm。全部 24 个 case 用一个 fit 进程顺序执行，每个进程固定一个 BLAS 线程，原 source/protocol pins 保持不变。训练参数、seed、候选和评价规则均来自原协议。

fit seal、calibration seal 和 RESULT 的身份会随路径、时序及执行环境变化；脚本使用本次实际生成的 pin 绑定下一阶段。任一阶段失败即保留日志和失败收据，不自动重试。再次执行需要新的输出目录。

每次重建均是同协议重复执行，不增加独立 seed 或统计样本量，也不能据此替换原参数或选择新方法。完整结果和模型位于输出目录的 study，启动器记录位于 REPLAY_PROTOCOL.json、REPLAY_RESULT.json 和 logs。

## 本次便携入口功能验收

完整干净目录执行已通过，原始收据为 PORTABLE_REPLAY_RESULT.json：

- 141 份源文件清单保持 5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331。
- 协议保持 fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34。
- initialize 至 confirm 的六次原 CLI 调用全部 exit 0。
- 启动器原字节 SHA-256：c6d87ee7608de4e6b5d41a27b0c9ea99add6e36ff87d8a634a6e4d9c09c4f8c2。
- 原收据 SHA-256：952e2cb2cc39014754a61326d68a26d67d37f280d9ec15bbb5b23aee55cc5e21。
- 额外 wall 26.368143697 s；子进程 user/system CPU 18.943214 / 0.383824 s。范围含源码提取和六个阶段，不含最初 ZIP 摘要和后续归档。这是独立入口验收支出，不混入原运行或 ROG 四进程复现的计时。
- 此次重复执行训练量仍为原协议的 5,790,411,072 dense MAC；没有原生 HIA 调用或部署采用。

原 REPRODUCE.py 保留首次恢复时的原始 driver；REPLAY_FRESH.py 是单独新增并实际验收的便携入口。
