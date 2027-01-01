# 旧 Cell gate 独立一次整数验收 V1

Root已在生产构造成功后授权一次本地核验。输入已暴露，不称data-blind。原JS参考a3fc2b1e...仍source-only；本次verify_cell_gate.py使用CPython标准库整数，不把其结果称为JS执行资格。

四份原JSON逐字绑定，执行时各parse一次，末尾只读回字节复核SHA。核capsule、三hidden段、76行；不读NPZ、模型、checkpoint、新64。候选1536B从已绑定body取得，再核独立旧候选SHA3b02be7c...；绝对行只复制，不RNE/相加。

独立算法：F32值=sign U·2^-149；normal U=(2^23+f)<<(e−1)，subnormal U=f。有限及|z|≤256门使U≤2^157。固定DEN=2^133，一次divmod后二倍余数比较、tie看商奇偶，最后加sign，零统一0。不调用生产分支式quantizer。

固定9728词只量化一次。逐词对照生产1536teacher中心；生产未输出8192protect量化词，后者仅独立计算，不声称逐词对照。重算768距离/98304坐标/294912减乘加、756min、12floor(D/4)、7776body。额外76query复用量化结果，对每query完整12球不短路：912距离/116736坐标/350208减乘加/912闭球比较。完整1680距离215040坐标645120主要距离算术；SHA/codec/Python内部成本另列，非零计算。

一个已知CPython3.12.16进程，-I -B；CPU10/12s、AS128MiB、CORE0、FSIZE512KiB、内部alarm30s，科学返回与最终身份核验后均查30s。外部timeout -k2s 35s及Bash time -p覆盖最终写出/退出，time为0.01s分辨率且含timeout小成本，不另加Python supervisor、不重试。内部rusage包含进程启动到记录时刻；内部wall从main入口起，均不含末次JSON编码/write/fsync/stdout/exit；外部RSS未知为null。

独占create-only out。完整结果≤262144B：全部独立量化向量、全部距离/min/radius、76全query、source/input前后身份、partial账本/错误/成本。stdout≤4096B仅身份与摘要。OS杀死/OOM/写盘失败不承诺完整回执，实际终态据exec，不补造完成。源码限定形状、位长与有限循环，并由资源上限限制失败成本。

冻结时实际0，不增综合资格suite。模型/tokenizer/new64/solver/NPZ/RNE/生产constructor/native gate各0。只验旧锚点离散门与字节合同，不推全分布或物理部署。
