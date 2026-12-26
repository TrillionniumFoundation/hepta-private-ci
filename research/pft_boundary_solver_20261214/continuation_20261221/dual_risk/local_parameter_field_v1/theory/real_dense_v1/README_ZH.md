# 完整旧 teacher 缓存的 dense 对照：准备完成，尚未实际运行

## 身份与准备结果

SOURCE_MANIFEST SHA256：
d3b63e87e9680f6377d88880dfc4774fcf84038c255b7c7b6e267aae9bc15754。

六文件冻结后只执行了一次预声明小维稳定性检查，
job 1a299bdaddc-d253-4e1f，权威 succeeded / exit 0，未重试。
PREPARATION_CHECKS SHA256：
7bac36da920e8d7068ca1ad7a5c2064ac5fb42b87322672f2b43e25d989d9824。

六个准备门全部通过：逆乘与独立 SPD 解、gauge 恒等式、定向 F32 单调/回存、
固定合成端到端、预算拒绝保留、源码前后身份一致。
最大逆乘相对差6.660967458065436e-14；固定合成用了85次完整求值，
返回 ambiguous_boundary 后按协议只做一次混合和存储，
最终 F64/F32 path=0.9512294556014899、relative gap≈2.730427232063284e-7、
whitened stationarity≈3.1268479451507236e-8。
这些都是 n=2,V=7 合成结果，不是33×50304运行结果。

准备检查窗口 wall 0.0339817819185555 s、CPU 0.031816937 s，
不含解释器/模块导入及最终JSON写入。
真实 teacher数组读取、真实dense拟合、模型调用、新语料/IID数组读取全部为0。

## 根代理发布后才能使用的入口

运行器需要 family 根、已绑定 SHARED_PARENT、全新 output 目录和上述manifest SHA。
没有 budget/threshold 覆盖CLI，也不支持重跑覆盖已有输出目录。
所有输入只按命令行提供路径；公开源码和结果不硬编码私有机器路径。

外部执行器必须设置：单线程、120秒、1 GiB、稳定唯一执行key。
内部优化96秒、最终数值108秒，保留尾部保存时间；
512是所有完整词表函数调用的总上限，已包含独立F64/F32验收。
失败调用先计费并持久化，硬终止必须连同权威进程成本、日志、
RUNNING/PROGRESS一起保留，不得只用缺失RESULTS推断成功。

旧scalar仅求解一次，同进程、同q、同完整父logits、同alpha。
一个独立gauge基线区分消除共同平移的收益。
dense采用完整50304输出方向、向量化O(K)逆乘和暖启动；
原型、半径、backbone及旧FIELD保持固定。

所有最终保存候选通过同一.951 F64/F32缓存概率门、
1e-7 whitened驻点门和[-1e-10,1e-6] relative-gap门才算通过。
scalar/gauge自身子空间lower与完整dense lower明确分开。
所有数值lower/gap仅为F64诊断；实际模型、自由生成、
独立总体观察仍未在此目录执行，新dense不继承旧G17。

## 固定存储政策

一次凸混合后，scalar向上存目标列；
dense向上存目标、向下存竞争列，并验证保存增量的F32回存。
这是预注册的一次算术映射，非额外拟合/搜索。
该映射可能改变能量、zero-sum和驻点；所有原门在存储后重新验收。
gauge基线不偷偷转成任意dense向量，其有限精度门另测，失败照留。
具体假设、公式和证明见PROOF_AND_SCOPE_ZH.md。

CANDIDATES会保留scalar理想/混合/保存幅值，以及dense提案/混合/保存向量。
结果保留所有内层状态、失败回溯、外层轨迹、共享准备、各方法及保存成本。
不能把缓存求解时间转记为基础模型训练速度。
