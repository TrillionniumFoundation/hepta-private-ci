# 物理切线冻结前逐项自审

## 已修的草稿缺口

原 `qvi_batch.py` 的 `CALL` 在定义处已除以 SCALE，step 的第一 observation 为

\[
c=a\cdot CALL+(w\,R(b)-M\,I(b))/SCALE.
\]

正确切线为

\[
\dot c=\dot a\cdot CALL+
 (\dot w R+wR'\dot b-\dot M I-MI'\dot b)/SCALE.
\]

本包未冻结草稿曾把第一项也包进末尾除号，造成重复归一。已只将 `dactive@q.CALL` 移到除号外；其余数学、初始/输入操作数、原父源码和旧实际均未改。原草稿完整保存在 `provenance/dg_physics_jvp.before_scale_fix.original.py`，全文差分另存。

纸面拒绝例：固定一个cell，取 db=dage=0、active切线在两个不同空间格点为+1、−1，其余为0。它保持总质量切向约束，正确observation切线为 CALL_j−CALL_k，错误式为该值/SCALE。原实数参数给 κ=4√5−8>2/3，SCALE=4+2(exp(−2κ)−1)/κ>4−2/κ>1；且CALL随正中心坐标严格增加。因此该差异确实非零。未来机器对照应使用实际保存CALL/SCALE原词，不能从实数不等式冒认libm的全误差资格。

新增独立 `dgr_physics_source.verify` 直接解析原forward和新JVP全文，不导入它们：从原CALL定义及原step抽取active项的符号SCALE系数，再与JVP比较。它通过另一份原forward而非另一份新JVP公式确定系数；两个有界AST负例是保存的真实错误草稿和外加一次/SCALE。未来saved入口会保存两项拒绝关系，当前未调用。这个来源检查证明受审语法中的尺度位置，不替代全部F64轨迹数值误差，也不把AST负例称为真实物理实验。

## 其余逐式范围

已对照原完整step/pullback检查：reset-observation导数R'=Q/R·exp(−κ(RESET−b))；amplitude/psi两条乘积；normalized boundary、四输入和后四交叉输入；sigmoid target与velocity；左右flux的相反速度导数；端点stay；FIFO、escape及新boundary处deposition。源码保留原deposition共同局部原子，未声称独立native证明。

另按peer来源建议补完整initial_direction和16×5 input_direction原字。这是保存ABI补全，不改变计算。返回138个dense数组实例是结构计数，不能误读为原scalar-tuple的128项限制。

本次仅原字阅读、符号推导、差分、AST/元数据。未运行qvi、JVP、VJP、reader或该负例。最终fresh保存消费者须拒绝重复SCALE、漏初态、漏16输入、错reset origin、错误季度份额、错TAIV置换等原件；未执行的拒绝例不记PASS。
