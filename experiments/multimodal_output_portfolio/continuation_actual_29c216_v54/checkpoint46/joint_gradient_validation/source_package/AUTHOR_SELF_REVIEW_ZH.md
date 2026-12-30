# 作者跨文件静态复核

这是作者静态复核，不能充任独立同行报告或运行实际。本包未执行 producer、reader、项目模块、模型、H、云任务或 Git 操作。

## 原字和接口

- 四个 `jg_*` 活跃模块与父 8cd860 及完整父 source ZIP 对应成员逐字相同；REFERENCE_INPUT 完整3575字节也相同。
- 父 manifest 的 `files` 是含 path/bytes/sha256/role 的列表；新 source bridge 按这个真实 ABI 解包，未误写为字典。
- 旧 ebd650 的六份控制原文和 MF 原字保留。新 I/O 只改变单件/总预留上限；namespace/schema、父源桥、两角色入口及 declared resources 的差分另有完整 patch。
- -I/-S 进程显式将已核验 controls 与本角色目录加入 sys.path，避免 isolated 模式排除脚本目录引起导入失败。saved 不把 math_source 加入 path。
- producer callback 顺序锁为 reference→observer→四次JVP各十根→local→八负例。错误阶段、重复序号、缺根或额外调用拒绝。
- reader 与 producer 角色共享的代码只有标准库 I/O、来源和资源控制；数学 reader 未导入原四数学文件。

## 数学审计重点

1. 点方差 raw-moment 与原 centered sum 的恒等；interval 方差的两种 extension 不混称逐字相同。
2. Q96 floor/ceil 唯一性，而非只检查一个宽根区间；全255＋40返回均核。
3. risk local g 的 simplex 等价类、q传子值、reset系数1、共享入边累加；三参数全部 gradient 行保留。
4. FD bound 是全参数线段统一 bound，未用两点差作为 Hessian 上界；4个方向、2步长、16偏移图齐全。
5. 独立 JVP 的40根观察只保存已存在的函数返回，不调用 compare 导致额外JVP；新 reader 用保存radicand重算关系，不求根。
6. law 的176中心矩约束确定全部质量、四个u导数和六个固定系数诊断导数；A/I的固定seed导数不等，负置换不空。
7. 初始固定μ层实际是G，不能以μ取代q；外部期望属于另一个目标。
8. h、β固定；未来控制它们时的两项偏导已明确，不把四维驱动小表称实际 actor 网络。

## 关闭与实际门

所有成功判定均要求一个函数entry完成、完整source-after、无保全错误、归档与report完整、receipt和H exit0闭合。STATE始终不预填passed。hard-close仍直接os._exit；因此最坏只保证完成fsync的原件前缀，不伪称必有完整失败档。

root templates保留false/null；future saved输入的actual roles均缺省空。source installer可创建源码，但不会启动任何数学进程。数学reader的direction overlap仅作必要条件，与完整局部关系审计、真实模型资格、真实同目标端点改善分别记账。

## 未闭合而未冒认的部分

本包还没有新实际运行或独立 whole-source peer。具体CPU/内存耗用由未来实际记录给出；所有硬限已声明，但不把AST或字节核验称性能实证。没有实际W、encoder、hard codec、native、target或动态actor训练。原八条负例是保存关系的明确损坏，不称八个错误优化算法已经运行。旧implicit actual与此前所有HOLD均未重分类。
