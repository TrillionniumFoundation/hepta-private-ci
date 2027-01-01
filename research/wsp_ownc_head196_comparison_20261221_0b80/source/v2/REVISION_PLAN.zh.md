# own-C 196-head v2：冻结前修订计划

本目录仅准备源码。原 v1 的逐字失败和首368诊断保留。确认64 original-AST 两父资格已经唯一执行、归档并发布 c03d9015622c5190432b2b436aeb31bf7fcc8200；其完整封存结果已绑定进本轮输入，不使用旧 checked64 forward 填充。

## 固定算序

前241沿原始 NumPy AST 缓存，后64使用独立 qualification 事件的原始 AST 新缓存。所有行的隐藏和原输出按 original NumpyPolicy.predict 中两个 MatMult 的原表达式重建，严格 F64 原字匹配保存 out4/out8。只截获 hidden，不改变算术 AST。不构造或调用全 Actor。候选应用只部分求值外层 W2 @ hidden + b2；从196参数数组构造连续 C-order 的4×48 W2和连续4偏置，保持原checkpoint构造布局，不能直接把4×49含偏置数组的非连续切片当作部署矩阵。

## 目标和比较保持

仍177拟合、两组已曝光64审计，7固定候选；实际旧48项 @ 加独立偏置 out0作为r=y-out0中心。Gram显式归约与审计仅服务固定二次surrogate，不能再重写 Actor/头部。直接KKT与PGD共享Gram/g/λ=.001/联合球、原既定eigh+60bracket+100二分、20/100/500/2000 PGD。φ49Δ与实际新48项头+偏置之间的F64舍入差单列。全部参数先封存，后应用305，再开独立law与旧评价。原C teacher图/maxDP缓存保持固定，不为新backend重新生成；其数值来源和与冻结learned图的逐字身份分别报告。

## 必须完成的输入绑定

复制/核对原 v1 allowed模型、world、teacher输入；仅替换后64的forward50和评价基线为成功 original-AST qualification 清单。后64由新两父动作决定复用或完整重评的基线，其SHA必须从SEALED_QUALIFIED_BASELINES和QUALIFIED_BASELINE_INPUTS验证。前241来源保持明确，不把三个事件时间称为同一进程或同一epoch。

本目录当前0 NumPy导入、0 hidden/Actor/fit/DP。最终完整source/protocol/manifest须根审阅后才能执行。

输入复制 job 1a29aaa9f4c-d253-62e2 已 durable exit0：1,290 allowed 文件、29,919,854 字节，4,880 个独立评价引用仅登记未打开。后64另复制已资格 X85，并在重建时逐字核对。新增 F64 safetensors 输出只作精确字节封装，父头和七候选全保留，live runtime 事务另行资格。

执行资源改为三预建 stdin 门控子进程；CPU 名义硬分区 882 秒，输出预分配 504 MiB，实际共享 H MemoryMax 2 GiB 在放行前核。最终收据计自身字节，失败和所有阶段成本保留。数学目标、七候选、固定 lambda/rho/迭代数不变。
