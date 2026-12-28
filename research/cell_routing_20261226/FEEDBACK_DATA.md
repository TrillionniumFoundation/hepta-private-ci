# 反馈实验的两份额外保留集

[取样与投影](feedback_extension.py) · [选项、输入摘要与压缩坐标索引](feedback_panels.json) · [上一轮输入](reserve_panels.json) · [第八批文本选择](hazard_eighth.json)

这里只发布两套公开语料的派生材料。此前 A 的测试前八批已有其他用途，B 的官方测试和保留训练部分的第一批也已经看过。新选取的题目保留作评测，均从各语料的训练划分取出。不把同一原题的十种译文当作独立样本。模型自身在预训练期间是否见过公开基准无法判明。

* A 使用 FitzGerald 等的 [MASSIVE 1.0](MASSIVE_DATA.md)，归 Amazon.com, Inc. 或其关联公司所有，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。在每个意图内按原程序排序，取下标 12 到 31，短组取剩余部分。59 类共 1,131 题，每题十种译文。与初始可见请求及第二到第八批比较，规范化后重复 369 条。
* B 使用 Larson 等的 [CLINC150](https://aclanthology.org/D19-1131/)，[固定版本](https://github.com/clinc/oos-eval/tree/828f8093932c8fe6ca7936c3d2e52903b1c523de)，按 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 使用。排除 1,800 条训练、48 条校准和上次预留的 3,000 条，保留余下按原来顺序每类前 20 条，共 3,000 条。与历史输入规范化重复 2 条。

两份语料均在本地离线运行 [E5 编码器](massive_encoder.py)，重新核对各自训练坐标和动作名投影，再分片保存有符号 8 位的 63 维量化坐标。坐标和样本索引是修改后的派生资料。原作者未为本实验背书。严禁将此公开基准导出方法直接用于私人轨迹。首次预处理把内存元组与 JSON 数组直接比较而停止，改为核对规范化 JSON 字节后重新执行。保留集取样、旧数据及指标没有变动。

~~~sh
# a 是 MASSIVE 存档目录，b 含 CLINC150 的 domains.json 和 data_full.json。
# model 是本地固定的编码器，out 必须尚不存在。
python3 -B feedback_extension.py "$a" "$b" "$model" "$out"
~~~

重新运行时，编码时间会改变清单文件摘要，核对样本摘要和每个矩阵的未压缩摘要。精确打分使用仓内原始清单及所有 feedback_a 和 feedback_b 分片。
