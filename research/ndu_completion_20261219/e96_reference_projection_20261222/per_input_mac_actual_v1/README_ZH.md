# E96逐输入锚定MAC与完整扰动矩阵：实际结果

实际 H 1a2a8704931-d253-1d370 返回整数0，完整双EOF、持久终态均成立。SOURCE与RUNTIME首末完整字节相同。这里保留10件原始JSON共1216390 B，Root全部全文回读并核SHA；原始单行JSON不经重排。

## 已完成

三种子7103/8207/9301每组512行逐输入MAC导数、2049条顶点记录（1目标+2048约束）。原64个坐标的梯度字、leaf、moments及hidden全部精确对应；96维逐输入均值恰等于原成本梯度，原cost extension与projection完整相同。硬目标为原quality/pixel/MAC及固定ε=1/512初始污染集合；尚未解新LP、形成方向或验证有限步端点。

新Fraction返回13202983，dyadic操作3244032；上游既有/重读成本另外保留，未将其抹除。新forward/AD/LP均0。原锚定MAC口径保留；不声称它是整数q+的实际导数。

H输出记录的188.25090434006415秒是脚本开始到stdout前的窗口，不是完整训练或全H耗时。源与输入读回、metadata、runtime账见原RESULT和H stdout。

## 完整数据所在地与交付范围

原结果根为 /home/qian-qi/.cache/ndu-e96-per-input-mac-vertices-result-282018167c22-v1，16原件共115057812 B。六件MAC_ROWS/VERTEX_ROWS gzip共114076620 B，其实际SHA/长度位于原MANIFEST。本提交没有复制这六件压缩数据，Root也未声称将115MB全部回读或备份到Git；后续有界求解必须直接读取这些固定原件、完整核SHA并拒绝变化。不得重建缺失历史或复用旧方向作为新求解结果。

旧CHECK里的归一化为norm_inf=1，而非l1=1。Bz=0是旧稀疏构造的选择；后续完整不等式问题应保持原硬目标≤0，不能无理由附加每个均值必须为0。严格root必须>0，零解不是严格成功。
