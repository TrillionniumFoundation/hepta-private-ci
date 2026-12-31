# 分阶段复验

从本目录运行。只有获得相应材料使用权、固定依赖和前置原件的独立实验方可以完整复算。不得合并各阶段绕过锁定。原件、映射和逐题数组只写入新工作区 quantity_tal 下。示例命令中 W 是含旧面板和模型读出数据的工作根。运行前设置单线程，复用既有离线 Python 依赖。首次工作区内不存在候选文件和任何同名输出目录。

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
W=../../work
sha256sum -c PLAN.sha256
python3 -IB prior.py "$W" | cmp - HISTORY.json
python3 -IB smoke.py "$W" | cmp - SMOKE.json
```

预案发布并回读后将 PLAN 设为已发布 PLAN.sha256 自身的 SHA-256。以下命令只获取登记的公开版本，不能用本地可变摘要代替已核对的外部记录。

```sh
python3 -IB acquire.py "$W" "$PLAN"
python3 -IB prepare.py assemble "$W" "$PLAN" > PANEL.json
python3 -IB prepare.py verify "$W" "$PLAN" | cmp - PANEL.json
python3 -IB audit.py "$W" "$(sha256sum PANEL.json | cut -d' ' -f1)" > AUDIT.json
```

将 PANEL.json 和 AUDIT.json 的摘要外部登记，验证后设置 PANEL。QUESTIONS 只含裸题数组的摘要。预测进程不调用投影器和计分器。

```sh
python3 -IB prepare.py release "$W" "$PANEL"
QUESTIONS=$(python3 -IB -c 'import json; print(json.load(open("PANEL.json"))["questions"])')
python3 -IB predict.py "$W" "$QUESTIONS" > SEALED.json
```

确认十臂摘要外部锁与本地一致，将 SEALED 设为已发布的 SEALED.json 的 SHA-256 后计分。只有统计量及必要的摘要可发布，不得发布原件和逐题记录。

```sh
python3 -IB assess.py "$W" "$PANEL" "$SEALED" > RESULTS.json
```
