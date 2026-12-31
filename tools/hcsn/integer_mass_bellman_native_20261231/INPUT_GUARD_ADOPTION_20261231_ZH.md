# 输入恢复与返回结构的最小校验修订

2026-12-31。采用前在 main 提交 3ab8153a16c6c0c70a9e9465d82fb3575143117b 逐字节确认两个目标文件仍等于审阅基点 79313c58a6dddcc25b03d75fa4f9ce24b2ecb639；本次只修改两个校验入口，保留其他源与并行研究。

## 行为变化

Clock 的 restore_gene/restore 现在先拒绝空 bytes 或超过 2 MiB 的输入，再计算 SHA 和解析 JSON。当前所有合法 canonical gene≤1,050,648 B、state≤1,257,605 B，所以此门不截断合法工件。F/G 权重、时钟、i32 样本、容量编辑和合法工件 identity 语义不变。

Native raw.parse_output 补充由真实生成器控制流推出的必要 reason 条件：zero-mass 对应零质量与动作0，horizon-zero 对应深度0，其他理由要求正深度，上界截停要求开启 prune 并选择终止动作，观察/终止理由与返回动作一致。不一致的返回现会拒绝。此门不是 Bellman 最优性证明，也不自行核对外部 query/config 或实际转移算术。

| 入口 | 修改前 SHA256 | 修改后 SHA256 |
|---|---|---|
| clock_memory_20261231/model.py | 1554d2fa4a1e46f7ab0d35b7ec7a83f0cd62e6883cb4d4f20ec50014633117f4 | 9adca7cf1d78581e0866efcfcc6cf6eba902c705e19bb1ad8c2a1f37c427b54e |
| integer_mass_bellman_native_20261231/raw.py | 4cc2bae3e495117c9da85c7af29b88961ec8b609879029adb36dd310af71556e | 57b4437d5512d763c7e9bd1ef564a63b9da85952b2d9379cd3696c09d76dc25f |

## 一次实际有限资格

[固定结果与完整源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e4129033b01e9249df467e7f6ddc2ca054dd6d78/research/pft_inverse_boundary_20261231_debb7f791085/audit/main_hcsn_direct_weight_interface_v1/qualification_r1)：19/19 项、38 条 fsync 事件。两个最大行/word 合法工件精确恢复；两个 cap+1 输入实际 SHA/JSON 哨兵调用均0；七种 reason 正例通过、八个矛盾理由拒绝。同一个 depth3/reason2 buffer 实际由旧 parser 接受、新 parser 拒绝，计在同一条案例。

RESULT 为7050 B/SHA256 77b629cadba6e3b36991f928f48f575f3c40b42c237848690b5480661d0a2de1；ledger6728 B/507c8399f739b0944230fec71bb21ae724d7825712e59076c2af9f665789ea64。两者是原始完整 UTF-8 字节。候选 parser15次、原 parser1次、Clock恢复4次；构造/恢复共2 Gene、2 Memory、8192 Sample。LLM、Gram、HIA/native调用均0。

内部 owned child 已唯一 reap/exit0，外层正常 H 也明确exit0且输出持久，源/协议bookends均通过。Worker入口CPU0.175292397秒，OS child CPU0.207529秒；不是原生性能对照。采用源码没有重跑这19项。

## 旧526的保留边界

原526次native资格、生成器/内核/回执仍按其固定身份保存；其冻结 host raw.py 是修改前版本，可从79313c58不可变提交和新资格目录 original_raw.py 取得。本次没有改写历史结果为“新runtime已经通过526”。

Host源码身份若纳入runtime binding，raw.py修订会改变该身份，必须保留真实新版本；旧runtime的准入不能直接贴到新build。此19项只关闭输入校验缺口，不追加HIA原生部署、生产模型采用或一般任务质量资格。后续按正常构建/版本准入继续，不重放原526或任何UNKNOWN请求。
