# 逐输入 MAC 与固定顶点行：直接薄入口

## 本包和原核心

本包只把已冻结 core_review_v1 的 execute 接到一个直接 Python 请求；不新增子进程 owner，不执行模型、AD、LP、Native 或 HIA。
核心 11 件保持原字节；core manifest 为 297506049c45c56c3445be1403c6d175ba1e2410ba503967a362429176756da5。
复用的原6数学/输入依赖、原 e96_io 输出、资格 Book 与 runtime/modules/publication 函数有逐文件 SHA；不运行旧资格 main、authorize 或测试。
固定3种子及512训练输入、epsilon=1/512/eta=5、不生成新参数候选。参考可行性仍未知。

## 真正执行的入口门

Root 先发布并完整正常分支读回本包和核心，再创建实际 AUTH。
AUTH 的 Git来源使用真实 connector observed_commit/full content+blob/ref update 字段，不要求虚构 git 子进程 exit0。
AUTH 只接收白名单字段；此前 E96 H0/digest/双EOF只使用Root已观测的公开终态投影，不复制私有H envelope。
当前 AUTHORIZATION_TEMPLATE 是不可执行模板，未填写的源身份和 false 发布标记不得视作授权。
入口只接受该 AUTH 路径与实际SHA，且只能创建固定新的 result root；既有失败目录不会清除或重用。
metadata/helpers 用已固定 Book/Gate 字节加载；原 source/runtime 首末全量身份复核。
固定隔离参数 -I -S -B、原 venv Python3.14.4/NumPy2.3.5，小端，无 Torch/model/reference_graph import。
NumPy/stdlib身份声明沿原 gate 的确切范围，不扩大成所有动态库或所有Python包已经验证。
源码读取只列实际复用文件；不扫描或修改原全仓。

## 算术与输出

核心重新检查原 admit_old、Aggregate 和 CostExpansion 的保存值恒等式，原科学前向和反向均不调用。
新13,202,983次 Fraction尝试、3,244,032次 dyadic差独立记账，原算术账本另列；不以新增AD=0抹去上游工作。
保留每seed512完整 c_x、2049完整 objective/constraint 行；未完成就是 incomplete。
MAC参考、整数q+真评估、共享参数可实现性与全局策略改进不混同。

VertexOutput 仅重载原 append：gzip raw stream 上限从32MiB明确变为128MiB。
原184MiB压缩数据总帽、64MiB单文件、16MiB行保持。Metadata另预留8MiB，完整树最终仍<=192MiB/32件。
这是一个显式新raw容量合同；其余原源码文件不修改，不通过全局monkeypatch改变旧 writer。
记录压缩已写、原始预留、逐流行数、所有close/latch错误及实际时间。
原输入33件首末66读/66,585,064B，维持原64MiB ReadSet；六gzip为72MiB+6独立EOF字节。
Metadata Book另有512MiB/4000读取帽，包含source/runtime和全部新输出回读；完整读取费用与原数据输入分列。
两个bootstrap helper完整13,132B另列，失败最多各1个超限返回字节，不隐藏该开销。
NPZ复用原有界目录/shape/pickle禁用合同；展开上限64MiB、单件16MiB。

## 成功、失败与时间

H拟900s/1GiB/CPU100；研究检查840s、收尾880s。Root唯一实际派发。
所有原数据末次完整回读，source/runtime首末一致、输出全部SHA回读、包含RESULT/MANIFEST的最终库存门均真实执行。
stdout flush后再核880s。晚截止即真实非零；先前RESULT中的passed不能替代实际H0/完整双EOF。
无子进程；本步骤不重新接入科学owner，也不处理任何历史UNKNOWN。
研究失败保留首次异常、清理异常、完整已登记成本、已返回字节与部分输出，未运行后续seed不算零成本成功。
预期成功输出16件：6gzip、3SUMMARY、AUTH副本、source前后、runtime前后、RESULT和MANIFEST。
完整执行仍须Root独立回读实际H；本源码交付不含执行结果。

## 验证范围

本次只写源码、静读和逐字回读，没有import/AST/NPZ/gzip/Fraction科学计算。
可审的主要新增实现仅两个文件，原算法不复制改写；通过完整旧成本/projection和全部96均值等值门发现接线错误。
不另加一般资格框架。若独立审查发现需要有限边界资格，由Root单独冻结并授权；不自动追加运行。

## V2：截止后保留已有失败账本

V1尚未执行，原件保留。原 RESULT 前的裸截止检查可能使首次错误及已发生费用未写入。
V2只把该检查的异常锁存为cleanup，primary仅在原本为空时设置；随后在原8MiB预留内尝试保存失败RESULT。
若该截止门已经失败，写完即输出failed/incomplete终态并return1，不运行更多算法或最终库存，不声明完整读回。
研究840/成功收尾880/H900均不变；超过880后的保存只是原H剩余时间内的有界失败证据，H0永不准入。
若保存也失败或H硬截止先到，仍为不完整且不可重放；不保证任何强制中止都能保存全部内存。
