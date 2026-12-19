# Q1 保存 H2 树 affine reference 独立静审

## 固定身份与结论

- 候选包：`e750f394f1be30e55d5b0c1074339cb97f78dab2`；source：`2f1d5c7bd1ab5ad7ade12bc63d456abfb09eacc5`，499 行 / 27,815 B / SHA256 `9fae9667c689a32b95f4e214a6d852480cdb736c6f7624de9579c5ba32ca5e55`。
- 合同 `1348f8a8b444ffa496192c12761d90d5312e28ea` 全 66 行、源码全 499 行、I/O 模板与作者阅读账已完整读；本声明范围没有静态阻断，无需修改源。
- 正常 Git 原字/身份核四件一致。实际 Q1 外 manifest 已完整读取；32 个 literal tree pins 全部逐项吻合，合 2,286,115 B。当前 Q1 ZIP 本地接收尚未完成，本审未运行 reference 或将前缀当完整输入。

## 数学与费用时点

1. 本代码定义固定四 profile：β∈{0,1}、κ∈{0,1/4}，Δ=1/64、W=±1/8、p=1/2。均值0、方差Δ、Q16 p/W/κ与15625µs均精确；κ=4的旧draft不进入该源。
2. 正 tilt ℓ±=1±κ/8 与 d=64/(64+β) 给 U=d·E[ℓξ]，ξ=v−right_fee；Z=4(ξ+−ξ−)。逐式对应 U=(Eξ+ΔκZ)/(1+βΔ)，含真实离散 g_y 项；d 不是连续 exp(−Δ)。
3. U 区间使用正系数的 continuation 下/上端；Z 下端用正支下端减负支上端，上端反之。Q32 floor/ceil 外向舍入后分别核真有理值包含关系。二原子点值余项为0，未把区间余项或 STOP 混合宣布为0/连续PRP。
4. STOP 是即时、已知 action 混合中的终止分支；generation 选中后才调用已知Δ条件步。count/16外部混合与深度0/1/2逐分支组合正确，不能将随机总时长换平均Δ送进原 Rust RandomMacro。
5. c0=10/64只在根左端扣一次；首/次generation右端费用分别5/64、4/64。βκ0展开所得路径费严格为10/15/19 over64，所以 value 等于原未量化完整法则 E[R]。它不等于原η=1 entropic CE。
6. 终端 G=Σq/8+min(q)/2、fee/reward与原 ties-even reward_q32逐叶核；reference 的中间外包采用另一种 outward rounding，二者未混用。固定complete范围内的值/费用/Δ/κ落在已审 Rust 数值域；此处没有构造或调用带真实 history/context/owner 的 Rust 请求。
7. 一个独立手算点 v−=1/4、v+=3/4、right_fee=1/16、β=1、κ=1/4 给 Eξ=7/16、Z=2、U=57/130，Q32外包[1883177968,1883177969]；仅小有理算术核对，不执行候选。
8. 这组费用是冻结目标utility charge，时间是预设scheme时间；不冒称硬件实测费用或时长。完整费用/原complete要求不允许未知填0，遇FAIL直接失败，未删除失败概率后改奖励。

## 保存树、输入与输出

9. 实际 W schema 是 complete-tree-payload-v1；每树9节点/76payload metadata/73叶/8branch，canonical path、payload索引、depth/count与count总1024逐项重建。public-key一致性表在每cohort重置，未把不同checkpoint误作同一策略函数。
10. 全32树pin、两个原主记录与outer manifest逐原SHA验证；accepted ef11与拒绝proposal95899分开。原HOLD使eval_initial与eval_final的每context四profile真值及外包应相等，源码会核而非预填。
11. 原raw ZIP固定22,907,415 B / d6dc671c…，同句柄前后全SHA；120 exact成员与目录size/路径表核。只实际读取32树、decision、verification和outer manifest的正文/CRC/SHA；不声称再次逐成员独立SHA核全部120，也没有重新codec评分2432媒体。
12. 128 tree-profile ×36 generation=4608 U/Z行，另header1、32 input、128 roots、16cohort、4train-diff、final1，总4790 JSONL行。八context均值使用count2/16，与等权1/8一致。
13. 四个直接stdlib imports，无网络/子进程/Torch/RNG/归档源import/AST。new output以xb创建、每行≤65536 B、总≤8MiB，普通写保8192 B失败尾；发生I/O或硬中断时不保证最终行。
14. 保留Fraction≤4096 bit与2,000,000个受检结果/序列化调用；临时乘法可约8193bit。此计数不是所有整数指令/CPU时间，源码无内部wall/RSS监督，ROOT还须选择并记录外层执行环境与限额。
15. 完整成功仍要求exit0/final.passed/输出完整回读SHA；原始CE∧B决定不改，连续误差/critic/owner误差保持未知、DENY_ALL。
16. 独立57项数据/常数核全通过。保留一条本reader负记录：初核误要求模板output也为null，实际模板已固定新绝对output而仅zip待填；已改为核真实模板，无源改动。该记录不表示候选失败或已执行。

本评审未运行reference/codec/interval/Rust/model/候选，未写ref或启动H。独立的Q1 exact-path只读传输不作为本代码成功证据。
