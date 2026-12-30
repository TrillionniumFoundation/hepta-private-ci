# 接口投影与时间正规化的分离对照

[参数场](argument_field.py)只接收候选。每个服务族 j 有两个读出矩阵，分别用于 test 形式的恒等读出以及向 dev 的签名转换。行 0 到 6 为域选择位，行 7 至 11 为局部字段指针，其余为零。HIA 核的每一行使用权重 2³⁸ 或 0。指针为 1 到 5，空指针为 0。被选行在任意可表示指针 x 上得到整数商 x、余数 0。字符串留在局部缓冲区。跨接口语义对应由手工写入的 ALIGN 给出。

**可证明的不丢字段条件**　令 I 为旧接口中已给出字段的非零指针集合。要求读出的非零指针排序后与 I 的排序相等。因每个指针的源编号唯一，此条件等价于在给定字段上形成双射。目标必填键必须全部存在。未表出的专辑字段、不兼容的播放设备或缺失接口触发整条暂缓。没有补入默认值。此结论不保证手工对应的语义正确，也不能保证城市、歌曲等实体的真实存在。

[结构检查](results/argument_field_test.json)核对 7 个源签名和 6 个目标签名。穷举两版本共 224 种键集合，分别通过原生 HIA 与源码解释器。测试用的合成值在播放设备一项有意不兼容。权重摘要、输入条件、日期边界和时间反例见[测试代码](argument_field_test.py)。

**主机时间转换**　仅处理已经提取的时间信息。依据两个分区的 Weather_1 和 Restaurants_2 接口默认日期提出假设，把 2019-03-01 当作局部日期参考点。它不证明数据生成器始终使用同一日历。普通星期取从参考点起第一次出现的该日，next 或 coming 遇到同日向后七天。没有完整解释英语相对时间歧义。显式月日缺年时取参考点当年，AM、PM 换成 24 小时表示，非法或未识别表达暂缓。日历计算在 Python 中进行，与权重投影分开计量。

## 六路对照

[单轮实验](argument_experiment.py)和[封存](results/argument_field_seal.json)保留原始输出、仅接口调整、仅值处理、合并、合并但参考日提前一天以及推后一天。全部使用相同原始候选，提前和推后两组只作敏感性分析。test 仍使用本身签名。主要指标继承[完整请求计分](argument_score_ZH.md)，逐条计原本正确改错及原本错误改对。已知基线结果和上界参与了设计，两个分区均作为回归。

[跨轮实验](argument_dialogue.py)保持相同日历与签名矩阵，用[暂存规则](argument_state_ZH.md)替换单句提取。对照为同一新算法每轮清空且不读 SYSTEM、只读当前和历史 USER、额外允许先前 SYSTEM。保留原始字面输出与合并读出。每一项字面字段在评分前检查来源说话者、轮号、起止位置和完整字面值。每个模式都对所有 USER 产出一条结果或暂缓，不传入参考方法、未来系统原文、模拟调用或 API 结果。

按[单轮结果](ARGUMENT_RESULT_ZH.md)所列四个目录，依次运行以下命令。两步之间对比本地和仓库中的摘要，不用测试结果选参考日。

```bash
python -B argument_field_test.py SPECS
python -B argument_experiment.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS > single.json
cmp single.json results/argument_field_seal.json
python -B argument_experiment.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS --score single.json
python -B argument_dialogue.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS > multi.json
python -B argument_dialogue.py TEST_ROOT DEV_ROOT TEST_WORDS DEV_WORDS --score multi.json
```
