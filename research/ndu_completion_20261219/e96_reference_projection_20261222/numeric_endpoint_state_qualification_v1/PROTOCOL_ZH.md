# 十项新状态的有限资格
本入口复用原 115 项 stdlib owner 的隔离启动、完整源码/runtime 首末 pin、源模块路径、100 秒程序/120 秒 H 截止和只新增结果的执行方式，替换其案例主体；不重跑原 115 项，不另建模型 owner。此前 12 项字值资格与实际 24/24 合格均不能覆盖这十个新状态。
新执行程序来自最终 frozen/qualification/e96_state_boundaries.py；输入是同一最终 SOURCE_FREEZE 的字节 pin，真实模型/数组不打开。原 runtime 的 158 件文件已固定，ast/copy/types 均在原清单。源码仅准备；本次 0 import/AST/运行。

十项按原 FINITE_STATE_PLAN 顺序覆盖零启动全拒、零启动未决、单种子、k3 首启动、origin→hit、首五门接受后跳过、首错后禁恢复、未决与实际拒绝共存、未启动种子的伪造 origin、父端伪造三 origin 费用。前八项运行真实 Search 和 Work；可完成的场景同时运行 BaselineReuse 的 begin/close_trial/finish/report 及父 Checker 的 constructor/begin/close/finish。伪造费用先核单 origin 独立 registry 为真，再修改保存的 origin_seeds，必须产生精确 baseline_reuse 差异。
为了禁止导入 Torch，唯一 AST 提取对象是已经完整固定的 BaselineReuse 原 ClassDef，方法体不改；初始化使用显式合成对象。所有 row=512、volume=16、NPY 注册计数、节点/文件内容均为有限状态夹具假设，不是实际模型、NPZ 或 trace 执行记录。没有测试或替代 physical attempt/open_volume/真实 NPZ 解析；这些沿用既有字节与原资格范围。此范围写入 RESULT。
每案例前后调用全局 TimeoutError 截止；预期拒绝只捕获指定 ValueError 和原文字，不吞全局截止。已完成 outcomes 在外层可变列表保留；出现失败仍保存部分列表及原 traceback，H 非零。写 RESULT、回读、最终单文件/1MiB 库存、stdout 前后均检查原截止；后置失败不继承 passed 字段。
最终科学 publication receipt 须携本次真实 H0/完整/持久/双 EOF 与 RESULT pin；gate 还须把 RESULT.source_files 逐项等同本次 SOURCE_FREEZE.files。该资格只覆盖分支和费用接线，不能作为物理五门或 epsilon 鲁棒改善。
