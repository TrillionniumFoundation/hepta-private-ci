# 费用位置保持参考：首次固定数学验证

源码在首次入口前已 seal/full-readback：
13a8569249b83716d0e41272bf9724142b1e6cad，
66892 B / SHA256 b9cca3b8767f562e463b7cdbf4b432b935143bd5994bb06c307afa0eed4a2ce5。

唯一入口完整通过，first_error=null，无重跑、无改帽或expected。
RESULT 49986 B / SHA256 c356a61604e404fc4c12b56f7853524206fd7f42aae3a6e265d4d143de389210。
0 H、模型、Reader、训练和新参数；原owner/profile/费用位置未改变。

## 已闭合结果

1. 一般通分多项式在E、y、c三个不定元下展开为零；共61次单项式乘法配对。
   数值部分另外核原分母正性，不靠几个采样点代替恒等式证明。
2. E=9/8的固定反例：A正确值-36/17，错误外扣费值-23/11；B=-21/10。
   正确选择B，优势3/170；错误选择A，优势1/110；精确位置差-5/187。
   E=1和c=0两个边界也严格成立。
3. 两层随机费用图分别独立计算U与正确W：
   C0=0时U=W=-1337940/750661；
   C0=1/4时U=-177612/86851，W=-623597/347404。
   两个初始C的interior W不同，表明终端gross表示不能丢掉已发生费用状态。
   每个相同(node,C)上下文均核W=U+C。
4. 共享bad terminal在两条路径上有不同C，分别缓存；共享good的相同C产生真实memo hit。
   没有按node id把不同累计费用混在一起。
5. 含Z依赖的BSDE点值：
   正确f(W-C,Z_W-k)-c=-29/8；
   不平移两个参数得-41/16；
   漏Z平移得-53/16。
   原drift加费用drift、原diffusion加k，以及terminal平移恒等式均独立核对。

## 实际工作

独立checker共有276条语义断言，全部通过；另6330内部guards、649有理结果、
2326 GCD步，max reduced21bits。语义断言和内部guards分开记录。

reference：19 flow调用和返回，4 tree evaluations，28递归调用和返回，
24唯一(node,C)结果、4 memo hits，1 driver点值转换。
reference有412有理结果、1222 GCD、4359 guards，
max reduced21bits、intermediate36bits。全部低于冻结帽。

记录7ms仅是缓存V8数学入口，不是模型/宿主/云性能。
原始完整trace、expected分数、实际计数、源码与proof一并保存。

本模块实现正确变量替换和拒绝错误迁移的证据，不把费用变换当作NDU改善，
不修改原owner的terminal收费。含随机k的C是形式semimartingale，
并非宣称原物理账本有扩散项。E是数学参数，不是已执行的分数时长。
