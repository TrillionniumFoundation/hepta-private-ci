# 对话级延迟反馈的新来源实验

[ReDial 项目](https://redialdata.github.io/website/)，Li、Kahou、Schulz、Michalski、Charlin 与 Pal，Towards Deep Conversational Recommendations，NeurIPS 2018。[许可 CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[固定公开压缩包](https://raw.githubusercontent.com/ReDialData/website/27ae7ac0c212af62ca6b873cd5f08a469eda411e/redial_dataset.zip) 只作本地输入，发布变换程序、聚合计数与评分，不发布文本、人员标识、逐条预测或原始对话。

提交前取得 ZIP，已检查内容摘要 b4875668、Git blob ea92d9c7 和三个成员的名称及大小，未展开训练或测试正文。分别检查了桌面 Python 的合成序列前缀和 Node 的 192 个前缀、8,064 组未知结果与 1,039 组数值。实际数量按固定归档实测，另与[数据卡](https://redialdata.github.io/website/datasheet.html)给出的 10,006 与 1,342 对照。若数据卡与归档不符，禁止修改分卷凑数。

## 先验和时序

以请求推荐方为用户、推荐方为系统，保留原顺序和原文本。只读当前及既往发言，按 STAR 的相同手工提示映射到 64 个地址。每次系统发言后预测未来还会出现至少一段与至少三段用户发言的概率。连续用户发言计一段。先终止本次会话，再将该段全部标签用于后续编辑。互斥复核包括来源两侧的参与者、会话 ID 与完整角色文本序列。人员编号仅作相交检查，不喂入模型。逐个处理测试卷，系统接收 begin、observe(t,i) 和 end(R)。评分端不向程序提供终点、长度、是否重复、电影标注或人物编号作为预测输入。共用 ZIP，读取器只在两份程序和训练产物固定后打开测试成员。本设计提供流程隔离，无法防止持有原包的人另行打开。

为兼容当前 65,536 计数边界，主表固定用前 5,632 个训练会话，首两段各 512，剩余七段按比例取整。直接沿用相同的 Q32 手填先验与计数写入法，训练模式会把所有前缀及两个末标签跟 STAR 旧提取器逐项对照。全量训练的 fixed8 只作附加比较，若超过容量不以超容表主张物理执行。两者均不做梯度更新。

[四种发布方式](redial_guard_zh.md)均用主表 fixed8，按完整测试原序独立运行，无窗口重置。主候选 linked 对照 separate、raw 和 frozen，另有 carry、adaptive、fixed24、fixed72 和全训练 extended8。每臂评分为两个视距的 NLL、Brier、十箱 ECE 分子以及错数，均为累积值。单独报告每个前缀的风险界。improves 要求主候选确有改动，且相对 frozen 两个视距均为前两项严格下降、后两项不增。passed 另要求对 carry、adaptive 也满足相同的分量关系，以及测试无人员重叠、重复编号和重复文本。数值对比沿用九位小数，仅为本次经验门槛。不声称统计显著性或多来源可持续性。

```sh
set -eu
sha256sum -c redial_stream.sha256
python3 -IB redial_source.py test
node redial_online.cjs selftest
python3 -IB redial_source.py train "$ZIP" > "$O/train.json"
node redial_online.cjs fit "$O/train.json" > "$O/fit.json"
sha256sum "$O/fit.json"
# Digest is the independent seal from the next training commit.
node redial_online.cjs evaluate "$O/fit.json" "$SEAL" "$ZIP" "$(command -v python3)"
```
