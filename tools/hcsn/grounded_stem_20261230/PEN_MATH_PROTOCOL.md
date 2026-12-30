# MathWriting 单字形外源复验协议

仅作非商业研究复核。Google LLC 的 [MathWriting](https://github.com/google-research/google-research/blob/master/mathwriting/README.md) 数据采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。依据[官方格式说明](https://github.com/google-research/google-research/blob/master/mathwriting/archive_readme.md)，symbols/ 是从真人 train/ 轨迹截取的独立字形，该目录使用 label，缺少 normalizedLabel。本试验把这些字形全部留作外源检查，不能记作官方 test/、字形独立采集或作者隔离。没有读取轨迹文件，已读取公开元数据和压缩包 HEAD。UJI、PenDigits 两分区已有反馈，全部只算开发数据。

1. 主要来源为 https://storage.googleapis.com/mathwriting_data/mathwriting-2024.tgz ，元数据标明 3096141721 字节。只取归档中直接位于 symbols/ 下的 InkML。全档应有 6423 个字形，筛选 label 去首尾空白后恰为一个 ASCII 数字的全部样本，不解析 LaTeX 变体，不按质量挑选。完整下载受限时允许同一对象的 HTTPS Range 分段并按原顺序流式处理。官方 1620634 字节的 mathwriting-2024-excerpt.tgz 单独作解析验证，不能代替全档或与全档合计。只有完整获取全档、字形数正确且十类齐全，才判定主目标。
2. 按 InkML trace 出现顺序读 X、Y，忽略时间。坐标向右、向下。复用 UJI 适配器反转纵轴，跳过笔间空白和零位移，按着墨弦长等距取 8 点；逐轴归一且取最近偶数，零极差轴取 50。有效数字但无可测轨迹时计拒答。不得以识别结果修改方向、重采样或分组。筛选阶段需读 label，分类器只收到坐标，所有判决完毕后再构造正确性。原始档案流过内存，保留压缩包摘要、分母和汇总，不保存墨迹、个人标签、逐项预测或作者表。
3. 主对比固定为开发前选定的 joint_pair_margin 相对初版 H0。由 32 个合成失误写入，总 800 字节。要求至少修复一项且不损失任何旧正确，并严格超过同 32 中心的静态修正、普通原型记忆、同写入数的纯几何编辑、初版 DTW 和同 32 中心 DTW。全档主对比若失败不能按分数改选方案。
4. 同报全部 20 个等预算消融，主分支的仅零斜率、仅非零斜率与事后按类内距离衰减的分支，初版、四代旧局部头、同坐标静态与原型头、纯几何、DTW 和历史 Rust 标量读出。后者只作对照。所有臂禁止写入或再拟合真人坐标、标签或分数。没有拿同作品其它数据做预热。
