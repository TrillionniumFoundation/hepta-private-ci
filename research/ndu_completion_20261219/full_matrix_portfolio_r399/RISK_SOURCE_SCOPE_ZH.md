# 严格风险区间源码接合

当前状态：SOURCE_ONLY；新的133调用资格尚未执行。
原 joint_moment_state.py 逐字保留，11423B / SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db。
risk_interval.py 为5720B / SHA256 8c16833efb624445d4de6d06e19c53a2331981abd51022e554e72aa73476eacb。
完整独审包：7dd95d775d222de8e28e958cc8dc34e706134e77。
全矩最终源码完整包：1f5bdecddca8ad31761d1a9ff7f757a71026b015。

整数平方见证给严格根区间，精确平方分支允许零宽度；N32的j=0因此不必逐字等于原手工规格的宽上端。
正常路径静态计数13次Work.op与1次isqrt；256-bit Fraction、8192-op门不变。
该模块核对声明mean/second/variance的算术一致性，不承担物理联合law或统计覆盖准入。
完整菜单将检验N32选择、负方差拒绝、超位宽中间前缀、费用和联合矩反例。
