# 固定 joint76 的单次 V8 Householder QR 对照

状态：源码准备，尚未数值执行。当前 local executor 为 offline，正常 HeptaRuntime 通道最近返回 tunnel_client_not_seen。本入口利用已可用的 functions V8 做小型有界计算，不部署云任务，不替换原生模型验证。

固定输入86463 B SHA256 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316，参考1536 B SHA256 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7，均来自5bc7574808480b593d7b2584a34b828c21eee427。输入中的F32特征/父行和36个正常F64十六进制目标按位恢复；参考不能进入 construct(raw)。

## 固定算法

X为128×76，按old32/teacher12/exposed32排列。每一步按剩余尾列的平方和选第一个最大主元，构造稳定符号的Householder反射，更新后续列。完整76步之后 X[:,permutation]≈Q R。一个三右端前代求解 Rᵀ U=B[:,permutation]ᵀ。把U补零至128行，并逆序作用保存的76个反射，得到QU。Delta=(QU)ᵀ，绝对行=P+Delta，最后各词用DataView.setFloat32执行一次转换。独立构造之后逐字比较384词。

固定尺寸循环，显式浮点加减乘除/sqrt最多4,000,000次；实际步骤计数先attempted，后returned，有限检查后validated。哈希/解析/内存/比较及内置函数内部工作不在该算术计数中。一个模型/NPZ/旧solver调用也没有。没有warmup、重试、调阈值或参考补词。

浮点残差228项及能量是数值观察。零对角只拒绝本次构造，不借对角线给新的精确秩或条件数。先前精确rank76和存储门的证据另有完整原件。

## 验收与成本

候选相同则仅继承同固定数据、同1536字节的192条存储保护门；不同是有效科学观察。两种结果都不是新的native forward、EOS、独立holdout或一般去中心化训练成功。完整F32/F64输出以hex保留并提供bytes/SHA。

实际可观察的是functions工具完成状态、内部Date.now墙钟差及算术计数。V8无进程wait4或单独CPU/RSS接口，因此CPU/RSS为null，不与此前whole-child秒数做速度比，也不称已落实Linux子进程资源上限。Date.now非严格单调，工具外层完成wall另外保留。

源码冻结/静态审阅先完成；随后只调用一次runFixedJoint76V8。此前SciPy QR始终未执行，保留为独立受监督环境入口。V8结果与SciPy结果不得混称。
