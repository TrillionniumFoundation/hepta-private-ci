# 完整 Qwen3.5-0.8B 上的 p50c 编辑与恢复

[设计](PROTOCOL.md)固定输入、思考开关、结束条件和判分。区别于[复算作者的离线记录](../reproduction/README.md)，本试验加载完整原件并自行生成。没有复跑论文中的 GPT 搜索。

[工程检查](smoke.json)使用不在固定 40 题中的短提示，加载完整模型的 852,985,920 个独立参数，24 层，CPU、BF16、eager attention，没有可训练参数，加载诊断为空。使用 PyTorch 参考实现处理卷积与 gated delta rule。底模、双层、只改第 15 层、只改第 19 层的首 token 全词表输出具有四份不同摘要，各次结束恢复两个张量。在最终底模上复算，输出摘要与开始一致。所得证据表明补丁到达活跃前向路径，质量需要另行评价。

## 复现

在独立新目录，使用带 PyTorch、NumPy、Transformers 的 Python。实际版本见工程检查。下列相对路径以本目录为工作目录。下载阶段需要公开模型与作者固定提交的网络访问。推理阶段本地加载，不启用远程实现。内存压力检查依赖 Linux 的 procfs。

```sh
python3 -B test_smoke.py
python3 -B acquire.py
PYTHONPATH=../reproduction python3 -B -c 'from tensor_replay import download,Path; download(Path("replay"))'
python3 -B driver.py
python3 -B probe.py tokens
python3 -B probe.py primary
python3 -B probe.py score
python3 -B probe.py single
python3 -B probe.py extra
```

每组五条按序计算。已完成批次必须匹配程序、任务、后端、张量与输入版本。每个进程前后都重核公开来源和底模输出，后续汇总要求各任务收据与跨进程初始前向摘要一致。短测试通过不保证在更新的运行库上逐字重现。回滚针对隔离内存副本，原文件不写。公开仓库只保留统计、程序和完整性摘要。

## 关闭思考后的首 token

[固定任务](tasks.py)共有 40 题。每类十题，每个目标数字各一次。四种权重共 160 次评估，提交的[首 token 摘要](first.json)仅含汇总。限制候选为 0 到 9 的 argmax 和直接取全词表 argmax 的正确数相同。下表负对数似然只按十个数字重新归一。

| 方案 | 复写 | 按位置读数 | 一步加减 | 和的个位 | 总正确 | 平均负对数似然 |
|---|---:|---:|---:|---:|---:|---:|
| 底模 | 10 | 2 | 10 | 0 | 22 | 1.495684 |
| 仅第 15 层 | 10 | 2 | 9 | 0 | 21 | 1.481215 |
| 仅第 19 层 | 10 | 2 | 9 | 0 | 21 | 1.523362 |
| 同改两层 | 10 | 2 | 9 | 0 | 21 | 1.510597 |

每种改动相对底模均是 0 道从错到对、1 道从对到错。第 15 层单独编辑的数字分布损失较低，但也少答对一题。不能从一题的差异断言模型整体退化，也不能用首步结果代替完整贪心输出。以同批封存的 generation/tokens.json 为根，在原目录运行 python3 -B first.py 可独立汇总这一部分，脚本不读取后续生成记录。
