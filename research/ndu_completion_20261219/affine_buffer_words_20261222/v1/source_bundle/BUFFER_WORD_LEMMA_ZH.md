# 同一 image 的 f1/f3 字节缓冲区：第一片源码合同
状态：SOURCE ONLY，未运行parser/AST/SMT/Native/H。本片只有实际绑定、原Core与独立八字节规范；机器/资格入口后继交付。
## 固定范围和ABI
完整image35798B/01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742；完整Core29964B/cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f。
f1=[8483,9406)、f3=[10329,11252)，各923B，4块、13/14源操作、frame992B；范围hash在binding中。
原f0只调用f1/f3，不为未调用f2增加任务。复用原bind_retained_affine的六输入及实际1080来源门，不重编。
RDI参数表：+0是P、+8是L、+16是offset；f3另+32是W。buffer占16B槽，不能把P和L分别放进两个16B槽。
参数范围32/48B；RSI指独立8B返回表。原prologue保存RSI，正常RET前才写返回字。
完整caller Array表示buffer和返回表的地址；private stack另作所有权投影，不把其scratch变化混作caller不变。
P/L必须稳定live；非空时P非零且P+L不回绕；长度和offset仍是完整u64，不用Python整数代替wrap语义。
参数、返回表、buffer、活动stack与不可变code的分离是caller/loader前提；文件SHA不证明映射或liveness。
## 独立字节规范
令I_i=(offset+i) mod 2^64，i=0..7；令j为首个I_j>=L，无则j=8。
每次合法地址为P+I_i；descriptor非回绕与I_i<L推出物理地址在[P,P+L)内。
f1在i<j时只读byte_i；j<8时abort，全部caller字节与返回表不变。
j=8时返回Σ byte_i·2^(8i)，只向返回表写little-endian八字节。
f3在每个i<j写Extract(8i+7,8i,W)；j<8时abort，保留已写前缀，返回表不变。
j=8时八byte写完，并向返回表写u64零。f3中途越界不承诺原子回滚。
word_specification按这8个位置独立展开，不读取机器结果或producer的passed。
## 原Core循环
b0置k=0；b1仅在k<8时进b2；b2将k+1后回b1。每到b1，k=已走回边数t。
0<=t<=8；最后k=8时退出。k+1不回绕；f1移位8k<=56、f3常量8均满足checked shift。
offset+k仍保留原mod2^64；不以成功路径的数值边界偷换所有输入语义。
f1累计字为前缀little-endian值；f3当前word为原W逻辑右移8k，memory为已写前缀。
越界在当前byte读/写前abort，恰为上述首j。空L在第一次byte前abort。
reference仍显式记录第9回边cutoff及header k!=t；后继须实际UNSAT，不能把截断默作终止。
## 实际机器补口
f1局部592/绝对9075的0f b6 00是MOVZX EAX,byte[RAX]，须完整零扩展RAX。
f3局部646/绝对10975的88 10是MOV byte[RAX],DL，仅写低8bit。
f1局部647的IMUL保留低64位，CF按signed截断，ZF未定义不能伪造固定值。
f3还有48 25 imm32的RAX AND。新decoder仅针对固定body；旧leaf decoder/profile保持。
唯一回边分别895→226、878→240；删指定边后需完整DAG，并按(turn,PC)保留cutoff。
UD2为nonreturning abort，保留此前caller字节；并发、信号和硬件fault不在模型内。
## f0后续接口
f0长度120888、output>=256、scratch>=288。权重末界39448；bias末界6680；input末界120888。
scratch计数0/8/16/24，row值32+8j末界288。正常源索引满足word字节范围，但机器调用槽及完整f0仍未证明。
最终scratch[32,288)→output[0,256)的borrow.read/copy_range/loan.end仍须对应实际指令。
本片不消费尚未完整闭合的F8作为通过事实；不宣称whole-affine、hardware或public lowering。
## 有限候选成本
每函数解释上限64块/256操作/128弹出状态、8回边；拟机器256指令/4096步/128状态、stack4096B。
拟每函数原五义务加cutoff/invariant和独立字节规范，共14主查询，另4具体反例。
每query1MiB，主proof合计60s；上限不是实际费用。完整薄入口/费用保留还未封存，不可派发此片。
