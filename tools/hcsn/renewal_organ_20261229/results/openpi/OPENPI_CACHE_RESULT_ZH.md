# 两份无标签页的预测关联摘要

执行 [应急预计算](OPENPI_CACHE_ZH.md)。没有读取参考，没有给出留出分数。[记录](openpi_cache.json) 的 unscored 为真。两组共 30 页，148 步，11 臂。每臂逐页独立计算，当前步之前的每个严格前缀单独再跑。每个有序组都验证与整数点积臂的逐项一致，三代编辑仅改变发出事件。这里的 costs 只记完整页主前向中各场的调用数，不含用于核验的重复前缀，也不代表物理代价。

固定关联方法为对输入和输出各取带终止 LF 的完整行字节。按输入行字节升序排列后，将每对输入与对应输出的两份二进制 SHA-256 顺序拼接，再计算整个序列的 SHA-256。输入行唯一，所以任意同排列不改变结果。交换不同页的不同输出会改变关联，除非摘要碰撞。该检查不恢复原顺序，也不替代正式封存。

[重建脚本](openpi_author.py) 只读作者问题，CACHE 与 TRACES 需使用新目录。[预计算脚本](openpi_cache.py) 调用原有预测和身份校验。恢复原序后使用已锁定 openpi_forward.py 写正式双分区输出，再用最后一条核对两种排列下的每页关联。正式评分须在这之后。

~~~sh
python3 -B openpi_author.py SOURCE CACHE
python3 -I -B openpi_cache.py CACHE TRACES
python3 -I -B openpi_forward.py ORIGINAL_DEV ORIGINAL_TEST SEALED
python3 -I -B openpi_cache.py openpi_cache.json SEALED ORIGINAL_DEV ORIGINAL_TEST
~~~
