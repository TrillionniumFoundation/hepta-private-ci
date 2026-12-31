# Stage D：固定 HIA 权重的完整 Predictor 回放

尚未执行实际 checkpoint 科学矩阵。C 源码、C 结果及原始 CURRENT 未修改。

## 固定比较

从 C 固定 `direct_B`、`projected_gradient_512` 的原 binary64 k，保留 unchanged 和 zero。D 不求导、不搜索、不根据新 split 选择候选。读取 HIA bridge 原生生成并与 C 逐字节相等的12个私有工件；每个工件为末层 weight [4096,64] + bias [4096]，266240 words / 2129920 bytes。D 只 copy 精确字节，保留 k=0 的 signed-zero 位，不重新乘权重。

四个 CURRENT 各反序列化一次（weights_only=True），使用 A/C 相同 SHA 固定源模块构造原 Predictor。每个 forward 完整执行 source→encoder→HCSN/context→decoder；hook只观察，不替换上游。验证所有参数身份等于C、每个split的上游h与unchanged逐位相同。候选结束或异常均finally恢复原参数；恢复后重跑三个split，要求h/z/Y/MSE/reconstruction全部逐字节等于baseline。磁盘checkpoint从不写入。

固定矩阵：4 checkpoints × 3 splits × 4方法，每split64条，batch8。12次装入、12次恢复；baseline96、候选288、恢复288，合计672个完整Predictor batch。0 backward、0参数乘法、0新图像forward。记录总墙钟／CPU、forward／恢复成本、原文件before/after身份及部分失败。ROG原环境一核单线程、nice15、2GiB，内部150秒／外部180秒上限。root独审并绑定已完成bridge实际SHA后才科学执行。

## 新 FSDD 池为 0 的实际证据

检索可读JSON/JSONL/NDJSON中的FSDD文件ID（仅源库存FSDD_RECORDING_PINS.json除外），17个匹配文件记录于EXPOSURE_QUERY.paths.txt，literal ID union为原重建lineage的384条：256原预训练+64验证+64测试，不能只排除后续NDU的192条。

随后发现更早`hx_strip_20261224/datasets.py`读取全部3000条，speech分类按recording index<5划分；`quality.py`再把2700训练域分2295fit、405validation，最终300test。真实`quality/speech-11.json`有实训／评价结果，sizes=[2295,405,300]。当前3000 WAV按旧代码规定的filename+NUL+原WAV SHA256顺序计算digest，精确等于该结果的`a2e8a660492f28d9eed6270b290d26cbc5c81d6077ce87d3c0ad5adf4d4ee696`。逐文件核对原pinned Git blob、PCM header与prefix；3000 prefix均唯一。

因此全项目跨研究exposure union覆盖全部3000，真正新录音池为0。完整私有审计SHA256：`7b7f88c6c545e4916158ef909dcde9e22a293bfca2ffd913970fa301fdd1d11c`。不得用“当前模型没训练过”替换这一失败结论。

## 三个 split 的身份

- validation：原已多次暴露的development64。
- test：原已多次暴露的development64。
- lineage_unseen：**仅对当前四checkpoint lineage未见、全项目既往已曝光**64条，speaker均已出现，不称新speaker或独立新holdout。

第三组先保存HOLDOUT_RULE.declared.json，以filename、WAV SHA256、4096样本补零PCM SHA256、长度+prefix SHA256排除原384及同内容别名。余2616按`SHA256("hepta-speech-stage-d-lineage-unseen-v1:20261230:" + filename)`升序固定前64，不看模型输出、标签或信号质量。先写MEMBERS.frozen.private.json，再准备PCM。规则SHA256为`decab4d5943c39d250271f344769a64d613fa22af75b57ae6aa4f6f2cf0d31e2`；manifest为`e83e097c75314e567fd91958f8bcfa15af33fa07ff09697f77e73e4e7667c88c`。准备阶段模型评价0次。

旧val/test沿用原64图像Y并校验CURRENT全部图像参数；第三组固定沿用原test图像边际。图像／语音任务概率各0.5，每边64原子，不存在逐条多模态语义配对。第三组F是旧test图像+lineage-unseen语音的混合经验法则，不是联合全新效用。

## 指标与限制

实际终端rounded binary64 Y的精确有理mean/variance及Q128根式区间，决定F相对unchanged、zero、PG的符号。另报64条MSE、平均逐录音MSE、有效样本加权MSE/MAE、global SNR及相对zero逐条胜／平／负。C已显示99%以上训练收益由静音解释；zero必须保留，不能将收缩收益称为语义或状态电路修复。

只验证两张末层参数张量的一维编辑族及执行／回滚链。不能外推state、FP/Reset、Call/Put、Belief、Continuation Q、NDU六模块已修复，也不能声称胜过充分优化梯度训练或直接部署到Pocket4 Laya。

## 入口与验证

`run_stage_d.py`、`d_model.py`、`d_data.py`为科学主代码；capture_io/capture_models/capture_sources/scalar_arithmetic/edit_scalar_math按C字节复制。`freeze_d.py --remote-directory /home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/9b72-speech-stage-d-20261230-v1 --bridge-result ACTUAL_BRIDGE_RESULT_LOCAL --bridge-protocol ACTUAL_BRIDGE_PROTOCOL_LOCAL`绑定C／bridge实际result+protocol SHA、12私有权重及全部数据，生成唯一协议和EXECUTION_REQUEST。已存在协议拒绝覆盖。私有数据只暂存private_inputs；root统一调度和发布。

6项针对性检查：规则与暴露身份、全部64行PCM/hash/mask、成员先冻结；合成模型forward→安装→恢复、signed-zero→静音、部分安装身份失败→恢复。默认Python无Torch，3项pass+3skip。找到本地旧研究Torch venv后仅执行合成测试，未加载真实checkpoint。首次测试发现replay列表初始化多一项，已在科学执行前修正；失败保留在TEST_HISTORY.public.json，最新测试状态另记。
