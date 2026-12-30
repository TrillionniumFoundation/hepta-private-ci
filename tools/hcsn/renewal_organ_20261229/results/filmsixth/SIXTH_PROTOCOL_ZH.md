# 第六组预登记及独立归纳验收

本次 768 条无题面输入与前五组所有 3,360 个官方位置互斥。每跳在官方归档的物理顺序上等分 16 段。每段只保留连续 16 条都未用过的起点，以预先承诺的私有随机种子和分域哈希选取一块，最后独立混排。共 48 块，每跳 256 条。题号互斥只保证抽到不同官方位置。语料同为作者合成语音，无跨说话者独立性保证。

抽样程序、密钥承诺与顺序承诺在源录音提取前固定。核验端先取得匿名 MFCC 并按源文件长度、CRC 及整个投影的 SHA256 复核。仅在预测端宣布程序、权重和门槛已封存后才交付匿名输入。提交完整预测并锁定外部 seal.json 摘要后，评分程序才解码第六组的官方主体及标签。官方原始文件整体校验摘要，按换行扫描定位行偏移。此前各批不读取任何答案。第五批不读取题面、不读取标签、不访问校准划分或预测，只将已冻结的无标签声学数组用于精确重复核对。因此第六组的题面交集只覆盖训练和前四组，声学交集则覆盖训练及全部前五组。

输入提交沿用第四组 subjects、top10、relations、answers 四个 JSONL，臂名限小写英文字母与数字。单独基准名表示用其对比所有其他臂，候选与基准的有向组合用斜线分隔，多个指定项用逗号分隔。所有臂先校验清单身份与记录结构，再加载真值。正式集合分数按提交的集合本身判断。主体与路径联合、三项、集合、宏微 F1、首位与前十、拒识、完整无重叠分组和配对改坏改对均沿用第四组定义。nonrefusal 单列主体和路径均非空的覆盖数及其命中，不替代全分母。

块级置换与第四轮算法一致，每个 16 条物理块整体换号。二值命中差用精确整数分布，宏 F1 以有理数累加，非零块多于 16 时使用预固定的 32,767 个共享掩码并作加一估计。双侧和单侧均包含相等的情况。整块可交换性是假设，多项比较未作多重性修正。抽样本身不足以证明这一假设。

独立同名片名诊断将 KB 连续同名三元组视为记录。只对多年份电影主体的一跳正向关系保留明确有年份和目标属性的非空记录。预先固定源文件首条、末条、最早年份及最晚年份四个规则，分别看官方双字段和每臂已交字段。报告完整集合改对及损失、逐题 F1 上下变化和宏 F1 差。未在每题选择参考答案对应的规则。诊断不改预测，也不决定正式分数。无论是否出现同名，保留所有样本。只发布聚合结果。

## 复核约定

核验端需准备配套前五组脚本、承诺、物理索引与缓存。设置 METAPILOT_HOME、META_SECOND_HOME、META_THIRD_HOME、META_FOURTH_HOME、META_FIFTH_HOME 指向对应的五个位置。plan 和 check 仅重放已经保管的数据，首次授权取数用 run。原始题面、音频、答案、抽样密钥和逐项身份不随包提供。

```sh
python3 -I -B sixth_sample.py "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$OWNER" "$PUBLIC" plan
python3 -I -B sixth_sample.py "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$OWNER" "$PUBLIC" check
python3 -I -B sixth_source_check.py "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$OWNER" "$PUBLIC"
python3 -I -B sixth_score.py --synthetic-only
python3 -I -B sixth_score.py "$SOURCE" "$PINS" "$CATALOGUE" "$PREVIOUS" "$THIRD" "$FOURTH" "$FIFTH" "$EXPANDED" "$PUBLIC" "$OWNER" "$DICTIONARY" "$MANUAL" "$SUBMISSIONS" "$SEAL_SHA" "$PROGRAM_SHA" "$COMPARISONS"
```
