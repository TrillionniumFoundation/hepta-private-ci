# V1 本地执行：资源预算退出，未完成全部枚举

固定 commit 为 `3514fefbcb70a39af19fe09799ebb30636a2cd86`。执行前通过 `git fetch --depth 1 origin <commit>` 取得对象，再对六件声明输入逐件 `git show`，确认本地字节完全一致；没有 checkout/reset 或修改冻结输入。逐件 SHA256/Git blob 记录保存在 `FREEZE_VERIFICATION_V1.json`。

实际命令为 `python check_actor_realizability.py --frozen-commit 3514fefbcb70a39af19fe09799ebb30636a2cd86 --output RESULT_V1.json`。进程以 exit 1 结束，原始 stdout 为：

```json
{"status": "FAIL", "output": "RESULT_V1.json", "wall_seconds": 61.35258778799971}
```

原结果的错误类型为 `ValueError`，原因是 `fixed cooperative wall budget exhausted`。wall 为 61.35258778799971 秒，CPU 为 10.233903313 秒；原预算是每小批核验的 60 秒 cooperative wall，不是硬进程组限额。九个固定边界例已返回，完整 16,807 网格与 5,360 棵合成树结果没有返回。不能把已返回的边界例当成完整枚举通过，也不能把资源退出当成数学定理的反例。

`RESULT_V1.json` 共 4,335 字节，SHA256 为 `7d6edda222776f3f10fc1cc62fa7c5656c68d61e60ef86a211e0074315c32556`。冻结字节、预算、原失败和输出均不改写。任何另一宿主上以同一冻结源码、同一预算进行的复核都必须使用新结果文件并单独记录；此页只报告本次已经发生的本地执行。

本轮实际模型 forward、训练步数、当前真实节点审计数均为 0。独立静态数学审阅与本次有限运行结果分别保留。
