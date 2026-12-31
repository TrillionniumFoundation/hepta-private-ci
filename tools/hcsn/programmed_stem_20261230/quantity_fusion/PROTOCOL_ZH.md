# 固定的盲评接口

唯一预定主臂为 `entity_protected`。输入 UTF-8 JSON 字符串数组，每次调用新建独立进程，原始顺序返回规范整数、有理数字符串或 null。题面仅作本次前向输入，无选项、参考、编号、场景或来源。模型不读取评估文件夹。所有臂的预测必须一起冻结后再评分。

- `T10_previous` 直接在同一批题上运行 `quantity_language/batch.py` 的 `assess(work,questions,"10","primary")`。保留原紧凑数位内核。没有下载或读取既有问题预测。
- `algebra` 使用第 34 层真实读回。按原 `program.Reader` 的整数触发权重选程序，Python Fraction 解释执行，多个不同候选则拒绝。
- `protected_short` 忠实沿用原组合规则。无汉字的问句优先保留旧臂非空答案，含汉字则还要求原代数扫描有效且数值个数不超过二。其余由代数臂提供候选。
- `entity` 使用同一联合镜像中的第 29、35、36、37 层和方程、量纲表。运行原 `Ledger`，从 1B 存档重建 HIA 数位程序，未启用实体的题保留原实体版的其他路径。
- `entity_protected` 在进入具名持有量或具名存储路径时使用实体候选。实体拒绝、持有量的显式查询物品与事实物品不符或无法核对、非空实体与非空 protected_short 数值冲突时均拒答。其余路径只用 protected_short。普通路径不看宽松实体臂的额外输出。
- `direct` 将第 34 至 37 层的读出改为同信息显式规则，保留同样的主臂策略、旧参考、图和 HIA。逐题检查两种生成方式与主输出相符。不主张直接规则缺少手写先验。
- `reject_conflict` 取宽松 entity 和 protected_short 的并集，双方非空且不同则拒绝。`entity_first` 和 `protected_first` 对同一对候选分别取第一个非空。不受主臂物品核对约束。所有冲突按精确有理数判断。

固定模型采用工作根的 `binding/algebra_image.u8`。联合镜像 SHA-256 为 `94a2a33a87c8054a5abaf275fe1793935839efa4fcc9cebb9159bcf575f500cc`。检查前 34 层与原 qlang2 图一致，后四层与其单独的实物读出一致。早期模型文件、主执行程序与此协议一同登记。未使用新题面挑选主臂。

在本目录运行，最后的输出目录必须不存在，父目录必须存在。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -IB batch.py WORK INPUT.json OUTPUT
```

各臂文件为臂名加 `.json`，紧凑 UTF-8 数组，无尾换行。另有 `SEALED.json`，含输入原字节摘要、规范化序列摘要、模型身份、各臂文件摘要、非空计数、总路由计数和纳秒耗时。各候选共享建模与执行进程，不从分段耗时推算独立冷启速度。重复前向比较应排除时间。评估端应先核对 `MODEL.sha256` 本身已登记的摘要，再执行，避免本地文件清单发生替换。
