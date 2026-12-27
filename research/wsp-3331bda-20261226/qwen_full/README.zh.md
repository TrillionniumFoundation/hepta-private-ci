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
