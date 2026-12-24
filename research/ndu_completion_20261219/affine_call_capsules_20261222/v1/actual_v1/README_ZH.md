# 三处条件调用窗口的实际资格与完整原件

H `1a2a8f15602-d253-1e498` 实际返回0，完整、持久、终态已确认，双EOF285/0，未超时/取消。18/18有限案例完成；19次真正Solver.check全部返回并满足预期：三窗口共3 SAT+12 UNSAT，四个错误接线模型各SAT。全部41原件323009字节均由Root完整回读、SHA/manifest核对，19个独立result逐项等于原report行。

| 调用窗口 | 字节范围 | caller指令 | 正常/abort前缀 |
| --- | --- | ---: | ---: |
| f0→f4 | [3737,3784) | 7 | 7/5 |
| f8→f6 | [18888,18949) | 9 | 9/7 |
| f12→f11 | [25305,25380) | 11 | 11/9 |

原R2七源、1080编译来源、六affine输入、33叶子原件及新源首末身份相同。0新叶子SMT、0Native、0HIA编译、0神经模型。主证明耗时0.7634113869秒；入口stdout前1.8199388669秒，实际显式IO返回74071297字节/2400次整读；这些是局部symbolic/checker费用，不是模型或GPU性能。

ZIP包含全部41件原字节，331275字节、SHA256 `0e9353dc54c43563b84c6ba1bf979ba62b2dc7a763dde4f9374e27e885060b8f`。使用已发表的`affine_local_leaf_checker_20261222/v1/actual_v1/pack_store_zip.js`标准ZIP32 STORE生成，固定1980-01-01时间戳不代表原mtime。Root检查每个成员SHA与布局，并远端create-only保存后完整二进制回读相等；没有另跑独立ZIP库或科学任务。

新report显式携带不可变完整text、代码/可写栈分离、callee摘要、caller已到达且live SSA在槽、有效初始化栈和无异步/并发故障前提。此结果证明固定Python Core/x86模型内的条件调用关系；完整caller可达性/循环、三buffer affine、hardware ISA和production仍未闭合。四个SAT的model_text是Z3诊断printer文本，可能自带省略号，即使单独的16k截断标志为false；不声称该文本是完整序列化valuation，完整查询与原结果照存。
