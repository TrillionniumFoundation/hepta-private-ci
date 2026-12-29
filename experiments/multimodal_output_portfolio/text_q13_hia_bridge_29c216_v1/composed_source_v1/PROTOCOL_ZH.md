# 保存 Q13 字的单次组合提取协议 v1

## 状态与授权

此包只冻结源码、静态Core、固定原件pin和拒绝式binding模板。作者执行的仅源码生成、原字复制/hash、AST/compile-only检查；没有运行 `compose_saved`、`run_once`、任何旧数学或HIA。根负责唯一后续提取与HIA阶段。旧97源、26320舍入、原unsupported证明均不变。

## 一次入口

根在模板副本中填写 `authorized_saved_metadata_extraction=true` 与最终MF；仅外部8份原件descriptor.path允许迁移，bytes/SHA和原normal的source_root/output_root/job/key不变。`new_hia_or_model_execution_authorized` 必须false。原模板保持false/null。

```text
python3 -I -B PACKAGE_ROOT/source/run_once.py PACKAGE_ROOT ROOT_BINDING.json NEW_OUTPUT_DIR SOURCE_MANIFEST_SHA256
```

PACKAGE_ROOT可整体原字迁移。根预建输出父目录；NEW_OUTPUT_DIR和其sibling归档/receipt必须未存在。源码复制到输出frozen_package后按相同MF逐字核验，适配器只从该副本导入。正常作业的request/start/status/logs由根另行完整保留；本入口不调用远程、网络、HIA或创建第二个子进程。

## 输入与准入

`contracts/INPUT_LOCK.json`固定原4,244,045B ZIP、354,874B receipt、原normal四件、prior READBACK_RESULT/PROCESS。只允许上述保存原件；不读取新目标、NPZ模型、媒体或encoder。成功路径核完整2408成员、21276552原字节、原97源、完整receipt/manifest、原752类/763调用与30433项先前独审身份。此处重读原档是元数据/返回读取，不是重跑原资格。

原档完整复制为 `extract/ORIGINAL_Q13.original.zip` 并逐成员核SHA/EOF/CRC。每个类请求/返回/检查的原path与pin进入新返回。依旧原资格的生成命名规则读取752类，每次完整映射RETURN先fsync+全字回读，再断言检查；失败保留请求、已返回值、部分进度和异常。未发生的函数返回不能伪造。

## 固定矩阵

成功路径共777个有界提取调用：1次admission、752次类映射、24次批序列化。无新量化、dot、原Core解释、native或数学参考调用。

每类依保存原件生成六case；期望分别复制4个helper返回、entry total第17opcode返回和最终N。新MAP每类5条依赖边，所有case的global/class/row/slot/ASCII/step、批号、局部位置、参数十进制字符串和期望来源保留。

输出24份188-case `WORKLOAD_00..23.v1.json`、对应base64、MAP、全部777调用请求/返回/检查、全局COMPOSITION_MAP及RESULT。每份warmup=0、repetitions=1。原两份376工作负载仍在嵌套原ZIP；不替换它们。4512是拟定新native调用数，提取器实际HIA调用数始终0。

## 资源上限

单进程CPU soft55/hard60秒、AS512MiB；工作55秒，总wall70秒（含最多15秒封存余量），根normal建议90秒。文件系统单文件32MiB硬门，普通报告≤8MiB，提取目录≤60MiB、外层预留4MiB，总原字≤64MiB、成员≤3072。归档逐write≤25MiB；启动需实际free≥128MiB。均为拒绝上限，不是已测完成保证。

source副本≤2MiB。check stream每256项和失败/fsync边界落盘，RETURN落盘会先同步已有checks。完整旧ZIP是唯一嵌套副本；新提取不另复制原所有数值JSON。全局MAP≤8MiB门实际检查。源码/normal/raw输入/返回为原字；新JSON明确为新投影。

只执行一次，不自动重试、不自适应分批、不换节点或门槛。失败保留first error与late/cleanup errors，不能让finally-return掩盖首错。资源杀死可能使内部最后receipt不完整，根normal的完整失败与现存前缀仍必须保留，不能标success。

## 完整归档和成功判定

输出含SOURCE_BEFORE/AFTER、完整frozen_package、ROOT binding、原输入和元数据结果。归档先写create-only `.partial`，完成所有成员SHA/EOF/CRC后以无覆盖link建立最终 `.original.zip`；原字相同的临时link随后移除。sibling `.RECEIPT.json`记录完整归档pin、成员表、source身份、各错误及实际资源。只有提取passed、source未变且归档完整成功，exit才为0。返回了preservation失败字典不得忽略。

正式HIA另行准入新Core：同一新context、同一源/ELF/proof身份、24批全4512实际返回均保全、逐原词核expected并核全MAP边。任何unsupported/trap/缺失/重复批均不能称完整组合通过。不能先evaluate旧unsupported ELF。提取器输出不授予HIA执行，也不构成硬文本新科学。
