# 空载校验与隔离复验

命令均从本目录执行。W 为工作目录，使用仅加载本地已核验 NumPy 与原有 CPU 运行时的环境。旧镜像、数字检查点和 HIA 依赖沿用 [quantity_fusion](../quantity_fusion)，原物理字段位于 W 下 binding/symbolic.bin。第一组命令不下载试题。请使用 Python 3.12 普通检查模式。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c PRIMARY.sha256
sha256sum -c CHALLENGE.sha256
python3 -IB rules.py
python3 -IB smoke.py "$W"
python3 -IB history.py "$W" | cmp - HISTORY.json
```

完整历史核对需原有的 quantity_next/private 来源、其 old 子目录中的 aggregate.json 和 ASDiv.xml，以及 quantity_external/private/history 里的 SVAMP.json、test.jsonl、aqua_dev.json、aqua_test.json、cmath_dev.jsonl，各自严格使用旧 [LOCK.json](../quantity_fresh/LOCK.json) 的原件摘要，不尝试替代文件。历史文件不是发布物。压力测额外需要将已核对的官方 PyArrow wheel 解包到 quantity_external/private/runtime/lib。所有新资料都在 W 下 quantity_external 路径隔离。

以下按阶段分别执行，不能作为一次连续流水线。TASK 取 primary 或 challenge，REG 是对应任务的外部登记清单自身摘要，须在首次获得相应数据之前记录。先运行主测组再运行压力组。检查脚本只读公开固定来源，无账户或访问凭证。原件可经授权通道预先放入对应 private 子目录，自有校验仍强制执行。

```sh
python3 -IB acquire.py "$W" "$TASK" "$REG"
python3 -IB assembly.py "$W" "$TASK" assemble
python3 -IB assembly.py "$W" "$TASK" verify
python3 -IB audit.py "$W" "$TASK"
```

核验两项元数据，并各自在外部固定 receipt.json 摘要。Q 是元数据中的 questions 纯题面摘要。之后才可为各自的任务释放匿名题面并运行一次实际预测。禁止读参考。

```sh
python3 -IB assembly.py "$W" "$TASK" release
python3 -IB predict.py "$W" "$TASK" "$Q"
```

最后只在两份输出摘要均已完成外部登记后开评分。P 为投影 receipt.json 的已发布 SHA-256，Y 为相同任务的 first/SEALED.json 的已发布 SHA-256。仅聚合结果和整批指纹可以发布。

```sh
python3 -IB judge.py "$W" "$TASK" "$P" "$Y"
```
