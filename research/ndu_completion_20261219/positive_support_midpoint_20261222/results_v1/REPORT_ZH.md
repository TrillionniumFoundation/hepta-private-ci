# 正支持格点有限资格：实际结果

固定源码发布bbdfc9f7ef086c02c5c8c3ac2a090397e0539082，正式freeze为58abc2a5c09a82dd9efac3304c3ae825fa985f18493d3678aec0ee9c4ed05749。11件远端内容/blob逐字一致，实际ls-remote chunk9ff5eb退出0后才启动。

H 1a2a2b3d9ae-d253-12aca实际succeeded/exit0，未超时，complete/durable/terminal confirmed全部为真；stdout64B/stderr0B，双EOF。315病例、4548检查、4863日志全部通过，21项work全等PLAN，源与两个选定runtime文件首末相同。模型、Torch、RNG、优化器、native调用均0。

## 有限结果与保留的负例

225个接受profile、63个支持不足拒绝，另17个输入拒绝和4个cell拒绝；1699个成功cell选择。五个路径例共15核表、916终端原子，包含10/3/10/3全部900路径。全部有理比较容差0；CE固定gamma=log(2)及整数完整回报，以精确矩比比较。

reserve-one可把固定例TV从1/16增到3/16；四阶段稀有支例真TV超过旧11/Q，新声明的1-A<=26/Q成立。同一law额外费用1使CE恰降1。每个正负检查、完整路径质量和换测度二阶矩数据均保留。

支持保证针对表示后的P*，不恢复上游已下溢的概率。K<Q时q+>=(1-K/Q)P*，K=1/K=Q另处理。原P/浮点q52、99候选、MNIST缺失及c_accept不变。此资格未接入真实模型、selected-only、LHS整批或HIA，不证明训练、质量或墙钟收益。

## 实际工作及时间

compile320（240成功、80预声明拒绝）；select1703（1699成功、4拒绝）；独立small-R cell1266、大R有理比较1734；新q的26次F64累计均精确且正宽。wall .091859994s / CPU .086215641s只覆盖gate起点到日志关闭及末次身份读取，不含RESULT/MANIFEST写入和整个H进程。

## 完整保存

START.json、RESULT.json及ORIGINAL_MANIFEST.json保留原字节。records.jsonl.gz无损恢复4863行/908183B、SHA d417228d1a66e5d43ff0af0f5e3b8e7a61e44bcd25a95c1a7ceac6548a285037。COMPRESSED_STREAM绑定压缩和原字节；PUBLIC_MANIFEST描述此交付。全部原始H请求/终态/双流及Git读取留在ROG transport_v1。
