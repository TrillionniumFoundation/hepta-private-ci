# 原生 HIA 全枚举及第三份记录的进程实验

[HIA 设计与边界](kroute_hia_zh.md)中的预期在桌面 CPU 的原版虚拟机上得到[实测](kroute_hia_full.json)。验证 26 件虚拟机源，实际载入 25 件。执行共 40,891 个主案例，其中原行 1、单数位错误 290 均正确返回，异位双错误 40,600 全部被拒。调用合计 11,571,420 步。另有 28 个控制，10 个返回，18 个拒绝。两个摘要、各步数、各类别计数逐项与 Node 独立解码器相符。试跑 200 个双错为其子集，未重复相加。保留三个数位同时改变导致错误修复的控制，编码层单独不能保障内容和版本。

[双记录实测](kroute_sources_run.json)运行 35 个 SQLite 对照，记录晚到和冲突各 3 次、拒绝 13 次。两份本地记录一同恢复旧版本后重试被接受。加入独立进程的[第三记录](kroute_witness_zh.md)之后，[实测](kroute_witness_run.json)的 20 个断点、7 组回退组合和 35 个历史事件均与另写的 Node 顺序模型一致。只有三份都恢复旧版本才在这七组里再次接受。单独退第三份、或同时退它与另一份时，均保留现状并停答。两份本地记录同步退回可从第三份恢复，撤销也能恢复。对还没有向用户确认、仅第三份完成的写，若第三份在本地同步前丢失，仍可重试成功。缺失记录及同序不同值均不提供肯定结果。

```sh
sha256sum --quiet -c kroute_run.sha256
python3 -IB kroute_hia.py "$VM" --full > "$OUT/physical.json"
node kroute_hia_check.cjs "$OUT/physical.json"
python3 -IB kroute_sources_sql.py
python3 -IB kroute_witness_test.py > "$OUT/witness.json"
node kroute_witness_check.cjs "$OUT/witness.json"
```

两个进程和三组私有临时 SQLite 文件在同一主机，临时目录完成后移除。故障由子进程直接退出、丢回复或恢复已关闭文件模拟。未测试独立故障域断电、实际用户授权、远端持久化或真实设备业务。该实验也没有将 HIA 的纠错图和三库更新合并成一次事务。
