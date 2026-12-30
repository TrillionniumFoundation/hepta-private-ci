# 语音关系路径的独立评分扩展

该增量依赖首批语音来源核查包。把 pilot_relation.py 放到 pilot_score.py 同目录即可。评分端读取作者官方题型行和预先锁定的音频排序。只在预测文件及实现摘要封存后读取题型测试字段。语音端不接收题型、原句、主题或答案。训练题型仅作评分器完整性核验，不提供给推理端。

官方题型由相邻角色组成，角色之间包含方向。电影到演员、导演、编剧、类型、年份、语言、标签、评分和票数分别记为 A、D、W、G、Y、L、T、R、V。反方向用小写。每条关系路径长度一至三，严格按顺序和方向比较。按原训练题型做结构核验，一跳映射 13 种，二跳 21 种，三跳 15 种，合计 49 种。未调用知识图库或预测模型给题型打分。

预测顺序与 288 项混排音频特征完全相同。每一行是只含上述关系码的 JSON 字符串。允许空字符串表示拒答，长度超过三或包含其他字符时整份拒绝。核对预测摘要、输入摘要、官方原始题型摘要、私有排序承诺及投影内每个特征成员。汇总严格路径全对、首尾关系、跳数、空答及非空错误。推理端若另有答案数组则仍由 pilot_score.py 处理。路径正确只说明关系程序解析，通过答案检验还需要恢复主体及正确执行图查询。

```sh
python3 -I -B pilot_relation.py --synthetic-only
python3 -I -B pilot_relation.py --train-control "$SOURCE" all_pins.json "$AUDIO_SEED"
python3 -I -B pilot_relation.py "$SOURCE" all_pins.json "$AUDIO_SEED" "$PROJECTION" "$OWNER" "$PREDICTIONS" "$PRED_SHA" "$PROGRAM_SHA"
```
