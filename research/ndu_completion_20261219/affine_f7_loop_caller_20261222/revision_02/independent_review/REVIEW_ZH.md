# F7 revision_02：共享 DAG 表示与求解接线独立审阅

## 结论与实际范围

完整读取 revision_02 共21件、164,159 B，首末全文与SHA256相同。重点审阅 serializer、query_once、receipt、入口及固定合同，未发现本修订的确定阻断。
REVISION_02.patch 的8个hunk、245增/11删逐字重建四个变化Python。六个原模型/资格Python与此前完整审阅保留的V1字节完全相同。
本审0 import、0 AST构造/解析、0 parser、0 Solver.check、0 H/process/Native/模型/安装/Git。仅源码、数学、文件身份和补丁字节核对。
V1失败仍保留：绑定记录称H 1a2a95254d7-d253-1f31f exit1，在覆盖义务序列化1MiB门停止，已有四次check为1SAT/3UNSAT。本轮未重新查询或执行旧H；这不是完整F7通过。
共享表示是否让全部真实查询在原帽内完成，仍需Root后续一次实际资格；本报告不替代该结果。

## 固定身份

源根：/home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_02

| 文件 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 2903 | 7729229323e144b671189037e557b6126c903a0fa3c7f740ddd2ea012b43258d |
| SOURCE_FREEZE.json | 2576 | d47dd2c9781acee18ee30bba6625fe2c18297cda515105f49a35a3cab5c19d61 |
| source/hia_affine_f7_dag.py | 9719 | af68c4958135e214eb4b70c338853fcf5dd4c45fff2919bd9f455c8241207211 |
| source/hia_affine_f7_proof.py | 14825 | 93408129e8805777c7b2a51089e1538d0ec0129ba5b7c61c32025cd7213e7844 |
| source/hia_affine_f7_receipt.py | 6127 | fbe47e4b4971a3f23f7bfddd86d19cf5f4fb7ee8ddd70d0b4aea45b9fd401a9f |
| source/run_f7.py | 15521 | e0838e813696b491b3fef807e7acd109fedcf40656fa7cfeba967f261c50253f |
| REVISION_02.patch | 15773 | 036f27444eb577096726d84329d43a60532bc7deb96cf39ba29b53febae71b09 |

完整初末读取身份见READ_IDENTITIES.json，精确补丁与未变源核对见PATCH_CHECKS.json。

## 原断言与共享表示

根必须是同一context内的有序Boolean；只允许无量词application、Bool、1..64位BV、Array(BV64,BV8)。未知算子/类型拒绝。
DFS先完成孩子再记录父节点；灰标记拒绝环，黑标记避免重复子图。原子、节点、边、arity、遍历工作均有明确上限。
只有非原子且原唯一DAG入边数加根出现次数大于1的节点定义零参数define-fun；其他节点内联。宏依赖严格向前，孩子顺序保持。
原自由常量用原sexpr名字和sort声明。原名字占用__f7d前缀或同名不同声明会拒绝；没有增加自由辅助变量或等式假设。
普通算子要求params为空；extract/extend整数参数及常量byte-array的sort明确保留。原atom与sort文本本身有帽。
拓扑归纳说明每个宏展开仍为原节点。结构摘要含sort、声明kind、atom/head及有序孩子摘要；它只是保存身份，不代替下面的AST相等门。
没有simplify、tactic、Optimize或隐藏Solver.check。持久身份不使用进程局部get_id。

## 保存脚本与实际check的同一性

脚本为原声明、拓扑宏、有序assert和唯一check-sat尾部。parser只消费不含check-sat的前部，在原context返回AST。
数量必须一致，逐根reconstructed.eq(original)；这依赖固定Z3的结构相等，不是表达式==、短hash或采样。
通过该门才保存完整query，创建Solver并add这些parsed AST；随后solver.assertions按相同顺序再逐根.eq原根。
两门都在started=true与唯一solver.check之前。parser次数不冒充SAT/UNSAT查询。
receipt核query原字节/SHA、1次parser、逐根相等数量、零额外自由常量/重写/check、独立result JSON与原row完全一致。
serializer.complete只表示表示阶段完成；F7完整仍要求七项started/returned、结果符合预定、来源首末同一和真实外层H收尾。
序列化/parse/eq失败保留phase、计数和耗时，started=false；未开始check不是unknown返回或UNSAT。
失败prefix缺query不能被完整custody接受；原入口只在主证明完整后调用成功custody，不把部分结果升级。

## 有界性与时间

每查询根≤64、节点≤65536、边≤262144、arity≤8192、free constants≤256、实际DFS首次访问深度≤4096。
文档正确将depth解释为显式遍历观察，不声称它是DAG所有路径的最长长度。
pop≤2Vmax+Emax+Rmax=393280；项访问≤E+V+R。共享节点只定义一次，其余非原子最多一个使用位置，避免按展开树重复。
atom≤256B、sort≤96B、结构摘要累计输入≤32MiB。单个有界descriptor先形成再登记；这不是全部进程CPU/内存硬上限。
每token在append前把唯一check-sat尾部一起预留，完整query仍≤1,048,576B；不先生成旧的展开树sexpr再截断。
每查询最多1次parse，前后检查原deadline，finally保存实际耗时；parser内部无强制中断保证，合作门与外层H界限保持区分。
主proof60秒、四负例总40秒、IO及stdout后160秒、H180秒/512MiB/CPU100未放宽。
七主加四负仍最多11check；每目录40文件/18MiB、最终32MiB/64文件和成功25文件集合保持。
共享表示不保证实际全部脚本必小于1MiB或60秒必求解；超限、未知、错答仍为incomplete。

## 来源、差分与执行边界

六个未变Python是binding/decode/reference/summary/machine/qualification_cases；完整image/Core、两个循环界、cutoff收集、f6新jam义务和七个主义务均未变。
helper同时进入proof.NEW_NAMES、入口ORDER、SOURCE_FREEZE及当前源首末身份；没有未登记import通道。
入口仍从已核原raw bytes compile/exec既有IO helper；无新owner、进程、求解器安装或Native后端。
九继承源、33原叶子证据、compiler/runtime selection、六实际输入和原权限合同与V1绑定逐项相同。
run_f7只有ORDER加dag与source_revision=2；原最后库存、stdout后checkpoint、首错/cleanup分离路径保持。
清单20件payload共161,256B，加清单自身21件164,159B；执行freeze的17件payload共156,667B与实际全文一致。
全部21件首末SHA和文本一致；未打开.hepta侧件或凭据，未改原失败、源或结果。

## 不能外推的结论

本审未发现最小修订的确定阻断，支持Root继续原帽内的真实有限资格；尚未证明实际通过。
callee/frame、不可变且分离text、固定Z3/Python语义可信基础仍在。硬件ISA、public caller可达性、whole-affine lowering_refinement及production adoption均未证明。
F8 V1固定绑定F7 V1，不能只换transport消费R2；后继应明确固定R2源与实际结果。
