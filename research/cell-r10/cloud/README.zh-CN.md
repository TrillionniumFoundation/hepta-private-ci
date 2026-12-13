# HeptaRuntime 结果账

4 份 Colab、3 份 Kaggle CPU 任务有已收集的实际产物，含源程序哈希与结果字节。window 的 4 份分别 342 个条件共 1368 个，rrK 验证外层提案次序，constC 验证准入规则和固定法，watch20 为 NAB 原口径。后者经重新检查后才取回，不能作为修正可见性后的结果。Kaggle M4 原口径和五笔历史请求仍待核实，见 reconcile.json。未把执行不明的同一请求再次投递。

从上级目录运行以下命令。此流程只重建和核对文件，无远端提交。router.py 记录控制器的计划、执行、检查、收集顺序，后续提交应使用新实验唯一标识，历史请求只读检查。

```sh
python -B window/create.py
python -B forecast/cloudcase.py
python -B cloud/check.py
python -B cloud/check_additional.py
```
