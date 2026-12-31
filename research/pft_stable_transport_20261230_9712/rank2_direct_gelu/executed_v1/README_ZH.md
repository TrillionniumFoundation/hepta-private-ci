# Rank2 直接构造、严格存储审计及接收成本

本批实际构造了一个新的 rank2 factor candidate；发送端和两条独立接收路径
均重建相同十字段。独立 stored-real 审计证明六组历史条件下目标概率均不低于
0.9、目标均为严格 argmax。数据为三个历史样例的两种排列，已经曝光。

## 主要结果

| 项目 | 结果 |
|---|---:|
| 完整 rank2 packet | 37,122 B |
| 完整 dense packet | 2,359,492 B |
| 实际字节节省 | 2,322,370 B，98.426695% |
| dense/rank2 大小比 | 63.560476 |
| 六组最低目标概率严格下界 | 0.900979024230145244 |
| 最低 selected preactivation 严格下界 | 5.999999854799493663 |
| 联合物理更新 norm | [49.273072263232321155, 49.273072263232321156] |
| 32 对 rank2−dense decode wall 差中位数 | +21.809191 ms |
| 配对 CPU 差中位数 | +9.384898 ms |

rank2 factor representation 指的是存储前的构造方式；F32 舍入后的更新矩阵
不保证数学 rank 恰好为二。新 head 与原 joint head 逐位相同，body 有
149,636 个 F32 words 与原 joint candidate 不同。联合 norm 比原 joint
严格增加约 4.50708e-8；这轮没有获得更小的更新范数，也没有证明概率改善。
它证明了有限条件下直接 rank2 构造、精确接收绑定与同一概率门的可行性。

## 成本与独立验证

构造只执行一次。上游完整 child wall 16.351098835 秒，CPU 7.621369 秒，
peak RSS 97,364 KiB；包括一个 candidate、六组 F64 reference 以及 71 次
decoder 调用。36 次 rank2 decode 加 constructor 一次，共 37 次 rank2
materialization。71 次调用含初次验证、warmup 和 32 对热态测量，不能当成
部署一个 packet 的成本。两个 encoder 均不重建。

严格审计随后只读执行一次，wall 17.724092866 秒、CPU 8.356466 秒、RSS
94,440 KiB。它完成六组 interval 图，新增 candidate、native、packet decode
和 F64 reference 均为零。77 项 binding keys 对应 75 个不同路径，前后字节
均保持。私有 exact witness 未写入本公开包。

单次解码的局部测量包含完整校验、parent 绑定、hash、复制和 materialization。
parent 冷加载、encode、网络与部署不在该计时内。不同方法的中位数相减与
配对差中位数已分别记录。测量波动较大，没有总体速度优势的置信结论。
在两者共用已驻留 parent、传输和解码串行、其他成本相同的点模型中，
完整字节节省与配对差中位数对应约 0.851887 Gbit/s 的临界带宽；这是条件
模型的计算结果，尚未实测网络临界点。

## 文件与身份

完整公开包 `PFT_Rank2_Direct_Public_Release_20261231_v1.zip` 包含 37 个文件：
构造 source freeze、合成控制、一次构造/receiver 结果、独立严格审计包、
成本分析脚本与独立复核。包 SHA256：
`c9b74f4e3daa24b992a2176a26c8637fc3b3650109a50f91f046c2f0d3c37a9b`。

构造 freeze：`aa51c2bedd749207e7a966842b0db600cdf4b53dd568f7857ee5b91567f4ce6d`。
候选 NPZ：`c36b6eeebbf7afc50bd5266cfb14bb3a2d82b7abbe5e12cd78dc7c411a115ca3`。
严格审计公开结果：`4d25578c8b842a433cd5b2a9f3a4f0b7173ba837193f386019ef085135bdd3f3`。
完整包清单给出各文件大小及 SHA；原始私有数组和见证另存用户 Library。

## 尚需独立完成的目标

native 全图回放、完整自由生成、未见数据、相对 BP 的匹配成本比较、跨主机
带宽与吞吐、多运营商并发冲突、HIA/MCP 原子提交和实际 NDU 收益仍需要实际
证据。原 design floor 6 的失败记录保持 false，验收 floor 5.5 没有替换
该设计要求。新一轮保留交叉项的全域参数族优化正在另一个固定协议下推进，
不混入本批已封存结果。
