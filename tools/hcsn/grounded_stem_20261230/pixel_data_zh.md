# PixelHelp 英文手机操作的离线验证协议

本协议测量一个问题。给定整条英语任务指令，以及截至当前步骤的控件列表，策略能否同时选中参考动作类型和目标控件？每个步骤使用原轨迹中的屏幕。某一步选错，后面的观测仍按原轨迹给出。全对任务数只统计记录中每一步都预测正确的任务，不能据此认定手机实际执行成功，也不能评价错误恢复、输入内容正确性或真实用户授权。

## 来源、拆分与权限

- 原始研究为 Li 等的 [Mapping Natural Language Instructions to Mobile UI Action Sequences，ACL 2020](https://aclanthology.org/2020.acl-main.729/)。使用作者 [公开数据仓库](https://github.com/google-research-datasets/seq2act/tree/133daa81b4007a2a7338692ca0968d8c43790bd6) 中的 [PixelHelp 重制版本](https://github.com/google-research-datasets/seq2act/tree/133daa81b4007a2a7338692ca0968d8c43790bd6/data/pixel_help)。指令来自公开手机帮助材料，人工标注步骤并在模拟器中记录控件。它与论文原版存在差别，也没有记录开放用户的任意自然对话。
- 解析约定参考作者 [输入加载器](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/seq2act/models/input.py)、[动作类型枚举](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/seq2act/data_generation/common.py) 和 [控件类型枚举](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/seq2act/data_generation/view_hierarchy.py)。本地读回器用 Python 标准库实现，无需安装 TensorFlow。
- 共 10 个 TFRecord 分片，74,658,859 字节、187 条记录。按原始分片选 9 为开发集，18 条记录，78 步。其余 0 至 8 为测试集，共 169 条记录。这是本实验自行规定的拆分，没有按应用、指令模板或时间去重。准备阶段核查过 8 和 9 两片的字段结构与数组长度，没有用 0 至 8 的标签值选模型。完整数据以 Git blob、SHA-256、记录数和每帧双 CRC32C 检查。各分片摘要在 pixel_manifest.json 中。
- 数据仓库要求引用原论文。本次查阅未见明确覆盖重制原始数据的再发布许可，作者代码的许可不能自动推及数据。分片、临时开发 JSON、逐步预测均留在本机。仓库只保留独立实现、协议、摘要和聚合结果。分片名称为 pixel_help_0.tfrecord 至 pixel_help_9.tfrecord。

## 评分前的信息边界

1. 入口接受 predict(instruction, screens)。每次只传入完整指令字符串和从第一个屏幕到当前屏幕的列表。每屏由若干控件构成。每个控件有原始槽号 index、文本 text、数值类型 type、可点击标记 clickable、两个轴的边界数组 x、y。坐标为原数据的归一化浮点数。93 个原始槽中，type 等于 -1 的填充槽被排除，其他槽号不压缩。没有文本的控件也保留。
2. 步数由控件数组长度除以 93 推导。预测进程不接收答案、动词与目标的对齐位置、任务编号、所属应用、未来屏幕、总步数、原文分段、奖励或成功反馈。禁止用总步数、测试文件名、记录顺序或其他任务的内容作特征。调用者须使用无跨任务状态的策略。分步对照可显式只读取最后一屏，历史对照读取允许的屏幕前缀。
3. 返回整数二元组，第一项为动作类型编号，第二项为当前控件的原槽号，或返回 None 表示拒绝。允许的动作编号为 2 至 10。动作语义依次为点击、输入、滑动、勾选、取消勾选、长按、其他、回到主页和返回。此处严格要求当前目标槽存在。无目标动作在别的数据集上应改用其他协议。reference_slot_absent 统计参考槽不存在的次数，仍放在分母中。
4. 预测进程用 Python 的 -I 模式，在临时工作目录中接收模型源代码和顺序请求。只有上一步返回后，下一步才发送。可重复指定可信模块目录，每次调用的请求独立序列化。工作进程不会被授予单独的测试数据接口。这属于协作式隔离，不能防止任意第三方代码主动读取本机文件。只运行已审阅代码，不接入主机操作、网络服务或真实设备。
5. 发出全部预测并关闭工作进程后，先保存只读预测日志和 SHA-256，再读取参考字段 verb_id_seq 和 ui_target_id_seq。按分片、记录、步骤严格顺序比较，日志错位和损坏会报错。评分只接受两个字段同时完全相等。拒绝、无效返回、异常与错误提议全部计入分母。

## 对照与结果字段

第一可点对照总是选择按原始槽号排列的第一个可点击节点。全文词重叠对照将整条指令和候选文字做 Unicode NFKC 与大小写归一化，按字母数字词集合计算交并比，取分数最高者。平分时先看是否可点击，再看槽号小者。无重叠时回退第一可点。两者都提议点击，无可点且无其他可用信号时拒绝。两个对照只使用当前屏幕。开发分片上，两者分别正确 9/78 和 44/78。

summary.json 分别汇总全部、首步及后续步骤。overall.exact 是严格命中数，overall.target 与 overall.verb 只看单个字段。tasks_all_steps_correct 统计每步都命中的任务数，task_macro_step_accuracy 对每个任务的逐步正确率等权平均。比较模型时应固定相同任务与相同计分，不得删掉困难样本。若观测测试结果后改动模型，原样本只能用作回归对照。

## 复算方式

从上述固定版本的 data/pixel_help 目录取得十个原始文件，置于私有目录 .pixel。若 GitHub 插件单次取文件超限，可用 base64 模式按每段 52,000 行连续读取，按顺序拼接、去空白、解码后对照清单。复算前可逐个核对以下摘要。

~~~python
from pathlib import Path
import json
from pixel_data import fingerprint
manifest = json.loads(Path("pixel_manifest.json").read_text())
for name, expected in manifest["files"].items():
    assert fingerprint(Path(".pixel") / name) == expected
~~~

以下命令先运行六个仅用合成数据的测试，再生成开发分片的无标签观察副本并评分。模型文件名按实际情况替换。副本与运行目录要求此前不存在，防止覆盖旧记录。测试调用应使用预先登记的 SHA-256，通过参数传递。若模型需要可信模块目录，给每个目录附加一个 --module-dir 参数。计划文件固定入口源文件、清单、读回器和评测器的摘要，外部模块及其权重还需另行固定。

~~~bash
python3 -B -m unittest -v test_pixel_data.py
python3 -B pixel_data.py .pixel
python3 -B pixel_eval.py dev .pixel pixel_policy.py .pixel/run_dev
python3 -B pixel_eval.py test .pixel pixel_policy.py .pixel/run_test --sha256 "$MODEL_SHA256"
~~~

开发副本 dev9.json 中按任务保留完整屏幕序列，便于调试。正式评分不使用该副本，只从原 TFRecord 经校验后逐步构造前缀。评测脚本不会将具体目标、控件文案或指令写入聚合结果。
