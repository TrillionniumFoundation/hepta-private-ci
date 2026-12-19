# signed-grid64 实际 19 叶独立原件验收

结论：**PASS_ORIGINAL_BYTES_AND_DATA_CONSISTENCY**。完整读取 Git 中现成的 19 叶、manifest/report、三份正常 H read_multiple_files 原文及冻结源码；独立字节/哈希、结构、已有区间和轨迹数据核对全部通过。没有运行候选、oracle、RNG、根搜索或新 H 请求。

## 1. 原件身份与完整性

- 接收索引：`3ea2b6fd79cc3205870acd0dfa85b968f0a46410`。
- 原 report：`c200c4c70e9380e460d8fd8d9e39acf9eb98f048`；manifest：`cbfa080f659b055df1c1743ef86859d20b3a775e`。
- 实际绑定源码：`e2b7b1c22c6a9ff9680b70d408345c8eb3779d2f`，20,235 B；独算 SHA256 `a24a7df3ec39f3a4c3d303e83e31d90a5236a20cf9cd2fd691207f9d9b94519d` 与 report 相同。
- 数学目标：`4952261ed464d5120805702179c5f5a4dadb3f87`。本次数据审不代替既有数学 peer，也不改其范围。

19 个唯一叶为 16 个 case JSONL、cases.json、rejections.jsonl、roots.json；逐件 Git/SHA256/长度与 manifest、接收索引以及所属 H 原文 text/size/version/eof 全同。三份 H 原文分别为 `685bff1e1d1917c5280781339a41c47656348ae8`、`827baf5b645b1b07fdfe00c63cb87fd4ea8603a2`、`7420030a539aff5c2242acd70f43fb0ab57640eb`，均明确 truncated=false、atomic_snapshot=false。

叶文件总 245,804 B；加 manifest 3,589 B、report 2,899 B，共 21 个业务文件／252,292 B。report.bytes_before_report=249,393 正好等于叶加 manifest，未误算自包含清单。宽整数 version 原字符串未重串。此前失败读取索引 `ebdf81829aeb31ef50709c19021b4b6783d96172` 及其四次失败指针保留；后续完整收件不改写旧失败。

## 2. 已记录数值包络与结构核对

65 组 p24/p96 原根表逐项核平方夹逼、完全平方 ceil、尺度嵌套；没有调用 isqrt 或二分。候选记录的 65×28=1,820 次迭代与 report 一致，原试乘上界数据均小于 2^56。

每 case 核原 h/d、positive/nonpositive 分类、4 个整数 counts、总 64、至多一个非正通道正分配及原 packed_word_not_used=true。负 d 的 component 区间按符号交换端点：原 lower/upper 均与提供的根表直接整数算式相同。

11 个具有正通道的 case 各保留 65 个 prefix。逐行检查已有 counts 增量、frontier 端点、原 max-L/最小 index 并列选择、排除 winner 的 delta、累计 Gamma、区间宽及 int64 范围；没有重新生成策略。所有 option 索引、非正分支 k/prefix 映射、L/U+Gamma、原选择、global upper 与 gap_scaled 一致。

16 个 oracle 行各声明 47,905 个 allocation，合计 766,480。逐项核其已有 argmax/selected 可行 counts 对应 p96 端点、strict gap 差值、候选包含关系及
`strict_gap ≤ gap_scaled·2^72 + 16Σ|d_i|`；verified 行的十进制分子/分母完全一致。全枚举顺序 SHA 是原 worker 承诺，本审没有重建全部枚举或重新生成该 SHA，不把汇总检查冒称第二次 oracle 实跑。

## 3. 关键结果及拒绝

| 原案例 | counts | gap_scaled（共同分母 2^30） |
|---|---|---:|
| negative_greedy_counterexample | [64,0,0,0] | 0 |
| all_negative | [0,64,0,0] | 0 |
| all_zero_ties | [64,0,0,0] | 0 |
| all_positive_symmetric | [16,16,16,16] | 576 |
| one_positive | [1,63,0,0] | 32 |
| mixed_sign | [0,2,62,0] | 56 |
| signed_boundary | [0,3,61,0] | 12,288 |
| zero_dominant | [0,64,0,0] | 0 |

其余八个固定 seed case 的完整 counts/gap/原枚举承诺列入 checks；全部与 report 对齐。未重新调用 PRNG；原 64 次调用与 non-IID 声明保留。

实际负例是 R=1、h=(0,−2,−1024,−1024)、d=(−1,0,0,0)：原错误 greedy 的 64 行都选通道 2，最终 [0,64,0,0]，上下界均 −2·2^30；新分配 [64,0,0,0]，上下界均 −2^30，严格改善 1。这也直接等于两个顶点的解析值 −2 与 −1；没有借用 R=N=2 的另一个理论例子替代实际记录。

12 条拒绝的 case 顺序、原输入和精确 reason 全核。h_float 的 0.0 原词与 bool/string 单独保留，未用 JSON 数值解析把 0.0 当合法整数。

report 的 16 pass、12 reject、766480 与 7380 worker checks 一致。按源码固定分支、11×64 prefix、19 个 inventory 和小行一次写入计算，pre-report need 次数恰为 7380；这是计数一致性，不宣称本审重新执行了这 7380 个 worker 检查。本次自有数据谓词数量另记，不能与 worker 数相混。

## 4. 实际成本与结论边界

report 原记录 CPU 2.540613 s（user 2.515588＋system 0.025025）、worker wall 2.9653081679716706 s、maxRSS 19,988,480 B、affinity [0]、nice 5、AS 256 MiB、FSIZE 2 MiB、CORE 0；其 cost.scope 明确只到 pre-final-report，不能冒充 H 端到端总成本。

本审仅以既有 Git/H 接收原文核数据，不重新认证本次 H 终态或只读 lease；跨三次读取不是原子快照。natural_model_or_hia_accepted=false、old_packed_gap_interface=false 保留。通过的是这个固定有界 signed grid 参考的原件与数学包络一致性；不外推自然模型、任意 NN、连续全局训练或 HIA native 已实现 signed 算法。
