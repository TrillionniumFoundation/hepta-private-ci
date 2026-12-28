# 复核步骤

工作目录为本文件所在目录。源数据由 [aeon 1.7.0](https://pypi.org/project/aeon/1.7.0/) 提供。
运行时不导入 aeon，直接从固定 SHA-256 的 wheel 读取原始变长 .ts 记录。
TRAIN 是 270 条、7 至 26 格，TEST 是 370 条、7 至 29 格。排除标签后，两份文件中没有文本完全相同的特征行。
序列以原文件从零开始的行号记录，训练与测试行号各自独立。

## 只核对已保存的预测

此步只需 Python 3 标准库，禁用优化模式以执行所有断言。

```sh
python3 -B verify.py
```

安装 NumPy 后，运行 `python3 -B report.py` 可从全部预测重算开发选择、种子均值与配对区间，
更新 [summary.json](summary.json)。实际环境使用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、
scikit-learn 1.8.0 和 PyTorch 2.9.1+cpu，单进程训练使用一个线程。记录中的耗时是共享机器上的墙钟值。

## 下载数据并核验推导、划分和 SVC

在装有上列科学计算包的环境中执行。只有下载 wheel 的命令需要网络。

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
DATA=$(mktemp -d)
python3 -m pip download --only-binary=:all: --no-deps -d "$DATA" aeon==1.7.0
export CELL_WHEEL="$DATA/aeon-1.7.0-py3-none-any.whl"
python3 -B -m unittest -v test_cell
```

测试覆盖复位概率与吸收密度积分、二阶矩和第二格分布、
16 个联合命中模式的风险枚举、因果性、配对初值、同一批样本的分箱和批量实现、原始划分和基线重建。
单测不重训全部神经门。

## 全量重放

以下命令重写当前目录的同名结果文件。建议在独立工作副本运行。
开发首两项是在增加读出选项之前完成的，四项开发记录均早于反序干预。
用当前脚本重放会附加相应字段。主预测的核验不依赖墙钟计时。

```sh
python3 -B experiment.py "$CELL_WHEEL" pilot.json --seeds 13 79 --modes ordinary hepta
python3 -B experiment.py "$CELL_WHEEL" reset_dev.json --seeds 13 79 --modes ordinary hepta --separate
python3 -B experiment.py "$CELL_WHEEL" mean_dev.json --seeds 13 79 --modes ordinary hepta --read mean
python3 -B experiment.py "$CELL_WHEEL" memory_dev.json --seeds 13 79 --modes ordinary hepta --read memory
python3 -B -c 'from report import choose; print(choose())'
python3 -B experiment.py "$CELL_WHEEL" primary.json --final --modes ordinary hepta --read mean
python3 -B experiment.py "$CELL_WHEEL" controls.json --final --modes steep endpoint hit_only --read mean
python3 -B experiment.py "$CELL_WHEEL" longer.json --final --modes ordinary --read mean --steps 270
python3 -B report.py
python3 -B renewal.py
python3 -B projection.py "$CELL_WHEEL"
python3 -B frozen.py "$CELL_WHEEL"
python3 -B verify.py
python3 -B -m unittest -v test_cell
```

[均值再现](frozen.py)按原 5 个种子重新拟合 Hepta。干预之前，先验证重放的 368 个预测与主记录逐一相同。
调整硬件、软件版本或浮点算子可能造成差异。主测试、反序和冻结干预用同一批样本，不能当作三次独立验证。
