# 时间更新与多跳问题迁移预案

数据采用 [MQuAKE-T](https://github.com/princeton-nlp/MQuAKE/tree/fb43dadc2d8cd19d08ce81c63d957b59deb3f3cd/datasets)。在获取此文件前只读到仓库介绍、格式例子和路径标识。已研究过同项目的两套 CF，不能排除重合。程序先用 CF 现有 102 条问题做输入和推理冒烟，未以 T 作调试。新实验前另对原来两个 CF 数据集重放改动过的默认路径，两个原始封存、全部路径支持核对和答复头输出均相同。

## 输入

预计 1,825 组，每组三问。原文件按固定 Git blob 和长度核验。[准备](acquire.py)只提取问题和要求改写的主体、关系号、目标串。按组去重、排序后打乱修改组。不附带问题与分组的对应。每批相同的词表用于该批的父版、合并和并行版本读出。模型读到词典中所有修改目标的名称。它不能看原始关系、别名答案、单跳问题、答案、参考链或题组号码。分离的文件和进程仍在同一系统，未提供硬件隔离或第三方保密。若遇格式差异将记录并单独提交读取修正。

1. empty 只有明确要求的改写，父版空。
2. basic 使用上一轮手填的 775 个实体先验。
3. wide 在 basic 上追加 [通用补充](../fact_scope/README_ZH.md) 和本轮手写的 [地点](places.txt) 与 [其他关系](relations.txt)。直接编为稀疏关系张量。加入本次要求的改写前，3,660 个显式三元组条目，3,544 个不同字面三元组，规范化后 2,509 个实体，21 种关系，3,444 个地址，其中 76 个多值地址不参与读出。包含历史任职、同名主体、假说和有意粗化的关联，没有统一有效日期，不可作为当前事实服务。改写覆盖父版，同一组多值仍拒答。

## 先后顺序

[多版本预测](forecast.py)对每组先验运行全部同一批问题。prior 只用父版，merged 将所有更新合并以 agree 读出。field、flat、agree 沿用 [HIA v9 版本交集](../fact_world/README_ZH.md)。其余 [权重头](respond.py) 只在 agree 给出候选时选择是否答复。保存首份参数和结果摘要，再以新进程运行 [评分](judge.py)。本批不得改权重。先做全部数据，另做排除任何一道规范问题与两份已见 CF 重复的整组，并依原序去掉任何一问与已保留组重合的后续组。相同实体或写入关系可以重复，独立于问题字符串重合。

- 唯一主候选是 wide 上的 confirmed。冻结的 8,192 字节头来自先开发后扩展的 CF 全反馈，三个题组以上且方向一致时改逻辑权重。所有实际到达的地址再次从两个事件执行 HCSN 物理推理。live 为仅获得已发出候选反馈的 CF 头，value 为按历史经验效用改写的头。either 是它们的未自改父版。其余用上轮手写控制。
- 主要验收要求全部与排重两个集合同时达到下列七条。效用大于零。正确和效用都超过未改写的 wide 先验。正确和效用都超过 basic 的同一头。保留 wide agree 至少 90% 正确且 agree 至少一次正确。比 wide either 严格增益、逐问不损其原正确。效用超过 wide flat 且正确数不低。最后，正确至少占全部问句的 10%。这是预先选定的低门槛，达标仍不足以说明通用问答达标。未达也公布所有对照。
- 正确依据原项目提供的新目标或别名，经冻结的 Unicode 规范化与分词后整串匹配。旧目标与新目标重叠不计 old_only。正确 +1、错误 −4、无回答 0。至少一问答对与三问全对按原始题组统计。关联的三问和重复的事实不视作独立抽样。

## 重放

先按原 [fact_world](../fact_world/README_ZH.md) 准备 deps、input、ext，Linux x86-64、Python 3.12.16、NumPy 2.3.5 和 GNU ld 2.44。以下从本目录运行。用于比对的两份输出标识和分数预定在各自完成后追加。

~~~sh
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -I -B acquire.py "$w/time_raw" "$w/channels"
python3 -I -B forecast.py "$w/deps" "$w/channels" "$w/candidate"
python3 -I -B respond.py "$w/candidate"
cmp "$w/candidate/PROPOSALS.json" PROPOSALS.json
cmp "$w/candidate/DECISIONS.json" DECISIONS.json
python3 -I -B judge.py "$w/time_raw" "$w/candidate" "$w/input" "$w/ext" | cmp - RESULTS.json
~~~
