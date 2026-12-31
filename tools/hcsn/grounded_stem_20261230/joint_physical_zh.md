# 一个 0.1B 实体检查点同时容纳关系、光学、五域进度和旧角色

[全权重摘要及读回记录](joint_physical.json)的 full 字段标识唯一联合版本。母体按 [scale_replay](scale_replay.py) 从固定来源重建，全部写入发生在 CPU。联合版本不是独立子体分数的拼接。读取时每个输入事件都先复位，再过 24 层。表与语法接口由宿主提供。

## 用 27 列恢复原来的 77 列

[原始关系](knowledge_physical_zh.md)用 11 个符号表示每条边。保留 7 个关系位、空值 0、多值哨兵 1023 和地址 1–1017。把地址和 7 个整数逐个按 11 进制低位在前拆为 24 位，后接三个校验位。没有引入实体类型或测试答案。三个校验位分别是各位按列向量求和后模 11 的结果，第 j 位列向量为

\[
(1,\ j\bmod 11,\ \lfloor j/11\rfloor)^T,\quad 1\le j\le24.
\]

再把校验列视作负单位阵。所有列非零，前 24 列首分量为 1，后两分量共同唯一且不同时为零。因此任两列均不成比例。改变一位或两位后，非零差分的线性组合必不为零。[Python 枚举](joint_fields.py)逐个检查 270 个单错及 35,100 个双错模式。每个模式适用于所有原字。该判定只适用于同一行、整数范围内的替换，不能保证检测三个以上错误。语义错答和伪造完整合法行也能通过。额外检查外部地址相等、整数范围和保留值。访问仍然需要外部授权。

## 同一份权重的实测

|第一层输出物理行，右端不含|用途|核验|
|---|---|---|
|[0,2)|未分配|相对 983 列供体 2,034 处 F32 不同|
|[2,29)|知识与行号，8,029 个非零值|1,017 个首跳和 187 个二跳由 HIA V9 执行。共 372,036 步，另拒绝 111 个异常输入。还原到 77 列的字节与旧模型相同|
|[29,34)|五个领域，621 个非零值|每域 96 个互斥计数依次占用不同地址。共同保留于同一模型。HIA 在五域的 160 个输入与 96 个边界点上成功，11 个负控全部拒绝，两时域所有 320 个 Q32 结果与原分体相同|
|[34,46)|共同先验和已适应的供体|从当前模型读出后送进上述 HIA，供体不吸收五域反馈|
|[46,57)|光学原型|11×16 个实测整数逐一等于原型。此项只核对光学权重|
|[57,1017)|服务、草稿和分类等角色|整表与旧版本相同|
|[1017,1024)|动作|129 个动作的浮点和整数摘要均不变|

[执行器](joint_physical.py)恢复的 999,711 个旧整数及这些物理行的最终隐藏值逐位不变。联合表最大取整残差约 0.001477。另用读回的知识表重算冻结的外部问答，全部聚合值相同，World 仍未达标。没有将已知题作为新留出。重新生成第一代媒体反馈只改动 115 个权重，知识和旧角色所在物理行没有位移。相同五行中的其他地址有 2,216 处 F32 位变化，整数均相同。行尾保留足够的取整余量，并不等于中间表示独立。两级分裂均核对了回滚和再写摘要。

## 复现

依照 [接口](interfaces.md)准备 VM 和 Python 路径。本目录下 WEIGHTS 为导出根，VM 为含 26 份固定文件及清单的根，OUT 为空目录。三个原始只读输入与[知识子体](knowledge_physical_zh.md)一致。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
node knowledge_cli.cjs export "$OUT/field"
python3 joint_physical.py "$WEIGHTS" "$VM" "$OUT/field" "$OUT/read" > "$OUT/result"
cmp "$OUT/result" joint_physical.json
node knowledge_cli.cjs score "$G" "$W" "$C" "$OUT/read" > "$OUT/score"
node knowledge_physical_check.cjs "$OUT/score"
```

[原进度图复核](revision_join_native.json)另跑 332 次成功、4 次拒绝，独立核对 Q32 保护和 12 个边界。用在线总数替换只读供体会改变全部 320 个槽。[声音协议的数字投影](pilot_receipt_native.json)也重新走固定 VM，两条匹配、12 次单符号替换被拒。后两组分别来自先前封存的输入，不能证明有实际设备收取。

```sh
node revision_join_test.cjs --fixtures > "$OUT/fixtures"
python3 -IB revision_join_native.py "$VM" < "$OUT/fixtures" > "$OUT/join"
cmp "$OUT/join" revision_join_native.json
node revision_join_verify.cjs "$OUT/join"
node pilot_receipt_check.cjs --replay
python3 -B pilot_receipt_hia.py > "$OUT/pilot"
cmp "$OUT/pilot" pilot_receipt_native.json
```
