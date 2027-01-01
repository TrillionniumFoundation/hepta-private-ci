# Native88 V5：根分发 metadata 修正与原科学实验

## 已观察到的 V4 终态

V4 run 53129065821、job 164521180347 在 B 的第29个 wheel setuptools 80.9.0 上以 WHEEL_METADATA_ROSTER 明确失败。原52对象的完整哈希、3个官方类身份、12项依赖解析控制、12项标签集合控制，以及此前28个 wheel 均已通过。原日志没有保存该 wheel 的所有 metadata 成员路径，因此“nested vendor metadata 导致旧全 suffix 计数不为1”在本轮准备时仍是代码定位推断，不能写成已看到的原成员事实。

原 A 获取52对象、335,617,260 B，52次正文GET、53次HTTP open（1次redirect）；B读取53份哈希对象、335,683,729 B。A wait4 CPU 1.076716 s、B 0.436717 s，合计1.513433 s；owner前缀CPU 0.106598 s、包含阶段的wall 7.079206474 s。0安装、0数组/模型调用。24件源身份前后相同，terminal_unknown=false，没有未回收子进程。全部原stdout/stderr、回执、job日志和两份原artifact ZIP已保留。

## 修正合同

env_supply_worker 只选择恰一层、非空名称的 `<distribution>.dist-info/METADATA`，必须唯一且0<size≤1MiB。所有 suffix 命中路径、根路径和nested数量在失败之前记录。嵌套vendor元数据保留为wheel payload。原Name、Version、Requires-Python、完整Requirement多重集合和完整Tag集合检查全部保留；WHEEL仍取同一根目录。官方格式依据：https://packaging.python.org/en/latest/specifications/binary-distribution-format/ 。

新增8项有限目录控制：单根、单根加vendor为2项接受；仅nested、双根、缺metadata、把WHEEL当metadata、过大metadata、空分发名为6项拒绝。原12项依赖和12项标签控制保持；B_GATE要求全部32项通过。新控制尚未在准备阶段执行。

actions_metadata 对CPython原源码内 bundled pip 使用同样唯一根判断，并保留完整路径诊断。原10000成员上界、唯一Name/Version解析、Name=pip和原版本记录语义保持。这是发布前的静态一致性修正；尚未观察到bundled pip实际失败。没有额外安装或修改原软件版本。

## 原科学与成本范围

24件供应/owner输入中21件与V4逐字相同，仅env_supply_worker.py、actions_once.py、actions_metadata.py变化。原16件science全部逐字相同；原science freeze SHA为3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46。12个rank-one补丁、88次forward、1136个正长度位置、6次完整76参数恢复、7项科学验收门、64条已曝光development保留输入和4条3步递归输出保持。原全局共享头0/64严格保留负结果及1/5000阈值保持。

52个锁定对象、335,617,260 B、CPython3.13.18、Torch2.14.1+cpu、Transformers5.24.1、39个wheel和12个模型资产保持。B worker为50秒协作deadline、父进程60秒终态观察及最多5秒cleanup；其后owner读取回执与保全成本另计，不能把整个B接收/保全也称为硬60秒。tar逐成员双遍历、类型/路径/重复/大小检查、逐文件写入及前后原52对象哈希保持。39个wheel验证及真实tar提取是否在这些限额内完成仍由实际运行判断。

原零owner自动重试、subreaper/pidfd/wait4、单CPU、nice15、8GiB AS、600秒独立science总预算、日志/磁盘/ZIP限制保持。setup-python动作内部下载重试行为仍公开在原回执合同内。

## 本次执行

新namespace为pft971240-rankone-actions-native88-v5；expected_before=0d596c67d682011d2c771bd7ab7fcfeed4d1b6b8。仅一次新admission push及run_attempt1。Root已核最终24件source freeze、3个修改Python AST、workflow YAML及admission引用；本地没有执行新解析控制或模型。原V1至V4、Colab/Kaggle/H的失败或UNKNOWN记录保持，不作自动重放。

用户已授权实验及自动GitHub推送，本文件把本轮具体工作固定为可核验版本。此次供应修复的成功不等于模型实验通过；实际科学结果、泛化、真实多运营商效率仍分别记录。
