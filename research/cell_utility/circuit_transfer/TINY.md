# 预训练模型的内部投影校验

[独立前向](tiny_story.py) · [C 适配器](tiny_reference.c) · [比较](tiny_verify.py) · [结果](tiny_verify.json) · [测试](test_tiny_story.py)

这次改的是已有预训练 Transformer 第五层前馈网络的下投影。先排除格式、分词、因果性、矩阵转置和数值不等价。此页没有训练收益结论。

## 固定输入和可复算性

[模型与训练说明](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/doc/stories260K.md)和[上游序列测试](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/test_all.py)。在本地目录 TINY 放入同一版本的 [run.c](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c) 和 [stories260K.bin、tok512.bin 两个数据文件](https://github.com/DaveBben/esp32-llm/tree/934dab4d242d259abd88678488ea3b62d4fca601/data)。两个 Git 对象分别为 cfebf5a594edee35c18c88b12ef45de3b6d9aaa9 和 be175e5ee3902928bcbaa538d4a62e462fe56414。与[另一处镜像](https://github.com/maddiedreese/gbc-transformer/tree/41c32f89a6e2dcd90bb3ece36ff7b949db5f0ea5)和 wupd1122/llama2.c-260k-rtl-fpga 的 models/stories260K 下对象相同。镜像一致仅是对象比对。脚本在解析与编译前对三个输入核对固定 SHA-256。仓库不带模型、外部代码和生成文本。

~~~sh
export TINY=/path/to/three/inputs OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B tiny_verify.py "$TINY" > check.json
python3 -B -m unittest test_tiny_story
~~~

本次 Python 3.12.16、NumPy 2.3.5、GCC 14.2.0，Linux 小端，编译关闭浮点融合。相同环境两轮结果逐字节一致。跨环境比较数值容限与离散预测。

## 结果及可编辑范围

五层、8 个查询头、4 个键值头、每头 8 维，词表 512。共 260,032 个共享及独立参数，不把旧旋转表算作参数。C 用逐词元 KV 缓存与单精度，Python 用双精度、整段因果矩阵和独立实现的 BPE。先复现上游 200 步输出的完整摘要。五段另写的探针总长 281，包含中文与换行，两端每个词元编号相同。再将 172×64 的秩一扰动真正写进 C 模型的末层投影副本，重跑这五段。两种条件共 762 个位置，390,144 个输出分数、131,064 个末层 SwiGLU 激活标量。最大绝对误差各为 3.214×10⁻⁵ 以内和 1.017×10⁻⁵ 以内。全部位置首选词元一致。扰动只是方向和接口检查。

固定输入时，最后的原始残差 H、SwiGLU 激活 X 和转置形式的更新 D 满足 H′ = H + XD。上游各层和当前层的注意力均在写入前，故在给定前缀上这是等式。若下一步改用学生生成的新动作，前缀也变，需重新计算。多层更新同样不能直接套用此等式。Stories260K 的预训练分布和规模都不足以代表通用工具模型。
