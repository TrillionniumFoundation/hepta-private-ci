# 固定输入与独立复测

[总览](README.md)各数字对应不同实验设计。完整重放在 Linux x86-64 上进行，按目录分别读取检查点、模拟器与计量脚本。保留 Python 断言，使用 GNU ld。可在单独环境安装[本机用过的 Python 版本组合](requirements.txt)。目录变量以下均为绝对路径。默认所有生成物写入新临时目录，现有运行目录不需要修改。

## 输入出处

|变量|来源|检查范围|
|---|---|---|
|HEPTA|包含本目录与相邻 R13 至 R19 的私有仓库完整克隆|归档 HIA 编译器对象 15bcef428334d8af90779463bf1aab84e7480193，执行器另行核对源文件摘要|
|CHAIN|[固定 Chain 候选提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/432b52fad4a1bfe62ea6240ee73312a57db88be6)|原开发计量脚本及依赖。无需启动节点|
|TAU|[公开 τ² 提交](https://github.com/sierra-research/tau2-bench/tree/d92229001ad574251e4696545abcae1e74c3edaf)|28 个文件，463,743,309 字节。与该树内 Git 对象名及三份 SHA-256 清单核对|
|RUN|[历史训练目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/116d2ca2800c1792d8ee7a211c94b1dd1f66f553/qualification/public-historical-a-qwen2-052-20261123/run)|两份 GPT-2 的六个检查点文件，见[原始摘要](transfer/checkpoints.sha256)|
|ARCHIVE|[SCAN 的固定执行包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6e769e5746ab22ddaa1efdb30e7c8a895bca344/qualification/weightcode-public-reproduction-20261130/EXECUTION.tar.gz)|SHA-256 为 d18552fd10126575faff0d91c9272429427a03f26ebc40f5515d7eed2b454c67|
|INVENTORY|[双仓重读命令](audit/README.zh-CN.md)的临时输出|可省略。其余校验仍复核归档的分桶、计数和交集关系|

以下命令在本研究目录执行，使用仅用于研究的私有仓库克隆。git archive 的输出只用于取出指定版本的检查点。tau2-bench 使用新建的独立克隆。不要把个人会话、支付记录、访问凭据或工作区配置放入这些目录。

~~~bash
set -eu
HEPTA=$(git rev-parse --show-toplevel)
OUT=$(mktemp -d)
TAU="$OUT/tau"
CHAIN="$OUT/chain"
RUN="$OUT/qualification/public-historical-a-qwen2-052-20261123/run"
ARCHIVE="$OUT/EXECUTION.tar.gz"
git clone --filter=blob:none --no-checkout https://github.com/sierra-research/tau2-bench.git "$TAU"
git -C "$TAU" fetch --depth=1 --no-tags origin d92229001ad574251e4696545abcae1e74c3edaf
python -B inputs.py > "$OUT/paths"
git -C "$TAU" checkout d92229001ad574251e4696545abcae1e74c3edaf --pathspec-from-file="$OUT/paths"
python -B inputs.py "$TAU"
git clone --filter=blob:none --no-checkout https://github.com/TrillionniumFoundation/Trillionnium-Chain.git "$CHAIN"
git -C "$CHAIN" fetch --depth=1 --no-tags origin 432b52fad4a1bfe62ea6240ee73312a57db88be6
git -C "$CHAIN" checkout 432b52fad4a1bfe62ea6240ee73312a57db88be6 -- scripts
git -C "$HEPTA" fetch --no-tags origin 15bcef428334d8af90779463bf1aab84e7480193 116d2ca2800c1792d8ee7a211c94b1dd1f66f553 d6e769e5746ab22ddaa1efdb30e7c8a895bca344
git -C "$HEPTA" archive 116d2ca2800c1792d8ee7a211c94b1dd1f66f553 qualification/public-historical-a-qwen2-052-20261123/run | tar -x -C "$OUT"
git -C "$HEPTA" show d6e769e5746ab22ddaa1efdb30e7c8a895bca344:qualification/weightcode-public-reproduction-20261130/EXECUTION.tar.gz > "$ARCHIVE"
python -B verify.py --chain "$CHAIN" --tau "$TAU" --run "$RUN" --hepta "$HEPTA" --archive "$ARCHIVE" --deep
python -B verify.py --hepta "$HEPTA" --tau "$TAU" --experiments
~~~

若完整审计的原始对象表可用，另加 --inventory 及对应目录。普通复查只运行 python -B verify.py。它会核对 Python 语法、归档摘要、相对链接、原始要求、主要代数和离线回归。深度模式增加模型恢复、设备模拟、分片和跨库回执重放。实验模式重训三个完整序列对照及分块传输，四个子进程各使用单线程 BLAS。优化器的全网格重训、历史大包还原和所有计时不由一次校验代替，分别遵循 [match](match/README.zh-CN.md)、[scan](scan/REPLAY.zh-CN.md)、[telecom](telecom/REPRODUCE.md) 等目录的命令。全仓摘要重建还需要冻结的历史对象继续可读。结果的双精度舍入和编译产物可能因平台而异。
