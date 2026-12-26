# 将实体检测和边界报价编译到 HIA

[写入与保持结果](VOCAB_ZH.md) · [机器程序](keyprice.hepta) · [生成器](key_price_src.py) · [调用与对照](key_price_check.py) · [运行记录](key_price.json)

Pythia-14M 的输入词向量先逐行归一化。登记 85 个实体，每个取含前导空格和不含前导空格的两种分词。两类检测都只读取当前前缀。浮点路径用平方距离驱动放弃权与冷启动报价。整数路径根据词表间隔直接选取两种可能的报价。这样能把进入分支的判断放到 CPU，跳过未激活的分支。此处没有测量端到端解码提速。

## 何时可以使用两个常数

406 个登记词元逐个对全部其他词元计算，最小平方距离 $D=0.174751940085$。浮点阈值为 $D/2$。逐坐标以 $Q=2^{14}$ 乘后四舍五入。任意一对不同向量的差在反量化后最多改变 $\sqrt{128}/Q$ 的二范数，故任何非匹配窗口的平方距离至少为

$$
 (\sqrt D-\sqrt{128}/Q)^2 = 0.17417508437 > \lfloor Q^2/10\rfloor/Q^2 > D/2.
$$

这条界针对已登记词元与固定输入矩阵。增加词元、改变分词或权重需要重验。浮点扫描误差以归一化残差和极小点直接求差复查，未做整词表严格区间证明。整数程序对能量为零输出已命中状态，能量至少为 $\lfloor Q^2/10\rfloor$ 时保持之前状态。两者之间返回错误码 255。每坐标限制在 $[-Q,Q]$，最长 64 词元，即使按分量最坏界，平方和至多 $64\cdot128(2Q)^2=2^{43}$。序列上限 128 词元。

未命中时 $v=0$，命中时 $v=1/2$。冷启动两路相位符号相反且初相为零，压力分别取 $-1/2$ 或 0。对 $b(0.0855)$ 与 $b(0.09)$ 作 Q30 舍入，得到 1162891553 与 1181483537。接口从参数区读取这两个值并检查范围和次序，具体模型值由调用方绑定。前缀上曾有窗口命中，就保留高报价。两种键分别调用，调用方再合并。这一简化依赖输入是固定离散词表，无法替代训练时的连续关系分数或普遍的双通道动力学。

## 本次原生验证

[Hepta 汇编器版本](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923) 生成 Linux x86-64 目标文件，代码段 7802 字节，文件 8584 字节。使用系统链接器生成临时共享库，再实际调用导出符号。共 2465 条提示、4930 次调用、40234 个逐词报价，与参考序列逐项一致。三个截短缓冲区、两个报价相同、落入未认证间隔、越界坐标六例均返回 255。无效请求可能先写入部分前缀，调用端须丢弃整个输出。累计调用时间 .360 秒，包含 Python 到原生的边界开销，排除分词、归一化、模型前向和权重写入。没有宣称完整 Transformer 的 HIA 运行。

## 复算

以下命令在本目录运行。Python 环境含 torch 2.10.0+cpu、transformers 4.57.1、tokenizers 0.22.1、safetensors 0.6.2、numpy 2.3.5、scipy 1.17 和 clarabel 0.11.1。目标机具备 Linux x86-64 和系统链接器。先准备三个外部输入。

- HEPTA 指向上面固定版本的干净 Hepta 检出目录。
- NEO 目录放入 [模型快照](https://huggingface.co/EleutherAI/pythia-14m/tree/cf967c0a9a04383db6f7b1108d86b2962634b4ac) 的 config.json、tokenizer.json 和 model.safetensors。另放 [六题 fixture.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/pythia_same_support/fixture.json)。[加载器](vocab_model.py) 核对全部摘要。
- DATA 指向 [CounterFact 原始数据](https://rome.baulab.info/data/dsets/counterfact.json)，文件摘要检查见 [加载函数](external_select.py)。

仅复算已归档的汇总数字只需执行第一组，使用标准库。第二组用已保存的路由数据实测 HIA。第三组从模型重建开发与测试记录，OUT 使用新的输出目录，避免混合不同软件或硬件版本的中间结果。时间和对象文件摘要可能随环境改变。

```sh
python3 vocab_results.py | cmp - vocab_results.json
```

```sh
export PYTHONPATH=..
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
python3 key_price_check.py "$HEPTA" "$NEO" "$DATA" .
```

```sh
OUT="$(mktemp -d)"
python3 vocab_experiment.py "$NEO" "$OUT/vocab_trial.json"
python3 vocab_cone.py "$NEO" "$OUT/cone_trial.json"
python3 external_suite.py "$NEO" "$DATA" "$OUT"
python3 known_runs.py "$NEO" "$DATA" "$OUT"
python3 subject_gate.py "$NEO" "$DATA" "$OUT" "$OUT"
python3 key_price_check.py "$HEPTA" "$NEO" "$DATA" "$OUT"
```
