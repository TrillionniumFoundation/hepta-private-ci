# 从定版公开输入重做多语言与稀疏连接实验

使用 Python 3.12、NumPy 2.3.5 和两个仓库的研究目录。没有远程模型调用、账户资料、现网读取或发放奖励。脚本只读原件，把新的选择和评分记录写入临时目录，运行结束自动删除。上游已计算的模型投影和菜单分差是本次输入，没有从原始模型重新生成。

## 资料

1. 沿用[算术复现](CALC_REPRODUCE.md)中的 ARITHMETIC_ROOT、TRANSFER_INPUT、COG175 三项。此次九项实验无需 SDK。若要另从头重跑前十四项，按该页指定的软件版本执行。
2. 从[上游固定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d104288753cf474b1122530c2fd790438590065/research/cell_routing_20261226)取得[清单内 29 个 JSON](menu_inputs.json)，放在同一目录 MENU183。包括抽样定义、两位教师元数据、投影坐标和两步分差的有序分块。保留原文件字节。数据及修改见 [MASSIVE 来源许可](MENU_PLAN.md)。
3. CHAIN_TRANSFER 指向[固定版本 Chain 的研究目录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/README.md)所在的本地文件夹，保留文件名不变。在 Hepta 本目录下运行以下命令。

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B menu_replay.py \
    --gsm "$ARITHMETIC_ROOT" --svamp "$TRANSFER_INPUT" --cog "$COG175" \
    --menu "$MENU183" --chain "$CHAIN_TRANSFER"
```

[执行程序](menu_replay.py)先并发重做多语言两步学生、核验预算、候选假设更新、相同标签训练、算术在线选边及 4,096 个固定图。新的预测记录交给另一个仓库，重新判定首步费用、按源编号移除和算术接收顺序。六份结果要求逐字节一致。另三份有浮点最大误差字段，要求误差均小于 10⁻¹⁰，其余字段完全一致。[本次九个结果](menu_replayed.json)实际全部逐字节一致。

## 只核对已有收据

只需两个研究目录、Python 和 NumPy。无需下载外部题库或原始预测。验证[算术记录](evidence_numeric.json)、跨仓文件摘要、独立得分、按人退出与核验成本，以及时间线。要从本地 Git 逐笔核对父提交，在第一行末尾依次追加两个仓库根目录路径并去掉管道。

```sh
python3 -B evidence_menu.py "$CHAIN_TRANSFER" | cmp - evidence_menu.json
python3 -B -m unittest test_evidence_menu
```

[复核程序](evidence_menu.py) · [复核输出](evidence_menu.json) · [故意改动数据的测试](test_evidence_menu.py) · [本轮历史增量](commits_menu.json)。历史在复现包发布前截止，含 459 个 Hepta、106 个 Chain 提交。首末相隔 23 小时 2 分，表示两个分支的发布跨度。不可据此推算 CPU、GPU 满负荷运行时长。
