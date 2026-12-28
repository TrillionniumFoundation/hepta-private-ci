# 固定工作与保全上界

以下为源码循环/shape推得的上界，**没有实测运行或内存**。原cf764的180秒/25MiB外层没有沿用。本片是值库，未附实际科学外层；后续root必须另外冻结真实资源、绝对截止和完整normal/ZIP合同。

## 固定矩阵

两行，每行Stop+4×2 child。每端点18 terminal、8 cubic、6 context列。所有模式都计算两种J和四H，不按结果增减探索。

| 单端点 | literal5 | law5/2 | law5/94 |
|---|---:|---:|---:|
| 终端log-law CE | 0 | 90 | 90 |
| 外层CE（action/event/context） | 48 | 48 | 48 |
| exp区间 | 260 | 620 | 17180 |
| exp端点 | 520 | 1240 | 34360 |
| log区间 | 96 | 276 | 276 |
| log端点 | 192 | 552 | 552 |
| ln2级数 | 1 | 1 | 1 |
| signed cubic | 8 | 8 | 8 |
| cubic端点二分步骤 | 3104 | 3104 | 3104 |
| terminal节点 | 18 | 18 | 18 |

外层CE：J action2，H event32，H action8，context6，共48。每个CE有两个LSE；支持k时用2k次exp、2次log。外层因此252次exp，8个tanh²再加8；终端90×2k。闭合必须与这组实际计数精确相等；支持和定义先在输入声明。

原exp每端点最多394个计数基础操作；一个新宽exp连同缩放/平方最多796。log区间保守按800计。最大组 exp 部分13,675,280，加log≤220,800、二分3104、固定线性组合/转换仍小于20,000,000计数门。输入解码/JSON/SHA不伪装成这些算术计数，另受固定字节和对象shape约束。整数基础上限4096bits，区间端点384bits；精确fraction输入分子分母各≤256bits，binary64本身按全部有限词解码。

## 字节与记录

输入原字≤4MiB；单返回≤2MiB；总retained原字≤320MiB；最多300 records。law模式147个数学单元（1 ln2+90 terminal CE+8 C0+48外层CE），各request/return，另原输入、2行汇总、最终结果，共298件；失败留至少一个终态记录余量。literal模式为136件成功记录。

单个94支持CE的primitive trace最多762项，低于继承Trace的1024项门。188个宽exp各由两个≤2304B点返回、≤384B区间返回、≤2048B宽包装组成；加两个log的≤4864B、两个≤65536B LSE、一个≤65536B CE与≤1024B范围交，总上界1,526,016B，连同固定请求/返回包装仍小于2MiB。CE request的94个word/interval≤64KiB；8个C0及其request各按64KiB；其余固定记录、4MiB输入和失败余量包含在320MiB总门内。记录越限或ACK不符就没有成功结果，不自动减精度或省略trace。

库自身只保留一份输入、两行少量最终interval和一个当前单元trace，不累积全部历史trace；caller必须采用有界流式sink，不能把320MiB全部留在内存再宣称同一峰值。当前未测RSS。未来外层可审一个512MiB起始AS提案，但这里不声称该值已通过或保证完成；有效输入/最大返回对象的shape有限，与原完整生成图的GB级内存无关。

库不创建ZIP；未来ZIP_STORED容量必须另加完整source/input/record库存和容器开销。不能继承旧25MiB cap。任何deadline/硬杀只保证已经实际ACK的durable prefix；未完成单元的当前trace仅在普通异常路径尝试保存，不能声称硬杀后必有完整归档。

## 明确拒绝

输入域外、非有限词、缺支持/乱顺序、重复JSON键、未知字段、coefficient非192网格点、exp或log域不满足、cubic初末括失败、计数不同、原件超限、ACK失败都拒绝。没有adaptive precision、自动重跑、隐藏候选或把“无法判定”改成通过。固定精度不保证任何两端点一定分开。
