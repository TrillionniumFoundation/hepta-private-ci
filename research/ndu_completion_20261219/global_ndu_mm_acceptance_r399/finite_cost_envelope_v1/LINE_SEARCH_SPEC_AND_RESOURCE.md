# 新两端点选择器：固定回归与执行合同

状态 SOURCE_ONLY，候选/测试执行0。根审后方可用新key执行一次。

| 编号 | 区分问题 | 返回/拒绝 | checked | sqrt |
|---|---|---|---:|---:|
|01|正m，x=7/8，J=9/20，全simplex gap0|返回|144|2|
|02|反向负m，x=1/8，同实际权重|返回|144|2|
|03|共同随机费用C=(1-z)/2，k=-1，选1|返回|132|1|
|04|β=0线性|返回|103|0|
|05|v=0、A随机、k=0|返回|123|1|
|06|B=0严格正向单调|返回|132|1|
|07|B<0、m<0|返回|132|1|
|08|m=0、x0=1/2|返回|132|1|
|09|无理2/√17，选7/16|返回|144|2|
|10|同无理根反向，负m端点反转|返回|144|2|
|11|无约束x0=2，裁到1|返回|132|1|
|12|line gap0，全simplex gap1|返回|123|1|
|13|float β|拒绝|0|0|
|14|bool precision|拒绝|0|0|
|15|第二矩257位，保已完成均值/原操作|拒绝|22|0|
|合计|15搜索/12原checker/12参考|12+3|1607|15|

参考以所选完整样本重算中心方差/中心协方差，平方不等式确认根，无新sqrt。
原请求、journal、返回身份、异常先挂report再断言；显式方法列表，failfast，无重试。
四模块依次原finite_cost_envelope、原affine_simplex、新affine_line_search、
新test_affine_line_search；不加载旧test_affine_simplex。
执行前/use/后源pin，解释器首末完整pin。入口 python -I -B RUN_ONCE.py。

## 资源与物理归属

单进程，允许CPU集合中最小1核。前置alarm5s，工作30s，独立留存grace5s。
CPU10/15s，AS256MiB，CORE0；每文件8MiB，总32MiB。
开始前 /home/agent 可用≥64MiB。解释器读帽64MiB，每源/manifest读帽64KiB。
输出根create-only；存在即拒绝。旧身份不改，未知运行不自动重派。

正常产物 START.json、stdout.bin、stderr.bin、RESULT.json、FINISH.json；
失败可另留 RETENTION_FAILURE.json、EXIT_FAILURE.json。
两路测试流完整原字保留，工具摘要不代替RESULT；外层非0不得按内部PASS升级。
kill/OOM/磁盘失效可能使尾件缺失，应保原工具状态/已有真实前缀。
不声称在不可写磁盘上仍能持久化所有内存。

## 完整序列化界

每次≤2场景/2坐标，晚拒绝仅1场景；work只存一次，返回仅保同journal身份。
1607条操作各用1024字节保守界（最多2个256位操作数、513位失败结果，
或384位root整数及两条根分数）。其余输入、各阶段、参考、错误trace、
owner元数据保守≤512KiB。因此固定RESULT≤2169856字节<4MiB。
实际仍保8MiB文件帽，完整保留，绝不截断。
这是固定15例界，不是通用256场景输入界；最大通用单次消费者须另备≥64MiB报告合同。
本固定owner不接受任意用户case或扩表。

全部physical_law/paid_cost/physical_affine_execution flags为false。
测试通过不自动满足模型/encoder/law/成本/统计覆盖/真实执行的上游前件。
