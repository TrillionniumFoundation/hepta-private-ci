# 复算从初态到实际四路交付的训练和评分

使用[固定语料条件](MATERIAL_ZH.md)与[比较约定](PROTOCOL_ZH.md)。每条问题明确给出比较窗口。为使两个问题都可回答，根编码含最初和最近四格各 64 个对数频带特征、末帧 64 个强度、两段均图差 64 个强度，另加两段音频能量和运动的四个对数值。最后两项为文字指令的二元独热输入。新增声音仅含新四格的 64 个对数频带，新增画面仅含新四格的 256 个强度，按通道各自标准化，空项补零。跳变不重读文字或前缀。编码还使用三项通道指示。

物理分支的每次输出先用当前八个边界初始化质量，推进四个子步。三组读出均将缩放到正负一之间的边界送入同一宽度的网络。灰度变化为 0.48 倍的 tanh，逐块作用在 8×8 个区域。内容 B 的静态参考是训练录制第 11 格图像的算术平均。A 可用最近获准的静帧。语音的逐频点相位取固定随机数种子 381520 产生的四段 800 点白噪声的单位相位，直流和最高频点为实数。所有请求复用同一相位，不直接复制输入声音。这种谱能量预测不保证语音可懂。

## 运行

在本目录使用可读公开版本的 CREMA-D Git 索引和新建的私有工作目录。索引应含固定提交的 VideoFlash 指针，原始媒体由读取器按该指针验证。需要 Python、NumPy、PyTorch、PyAV、Pillow 与相邻项目已有的依赖。PYTHONPATH 应保留已有包路径。程序运行在一个 CPU 线程上。大量重复媒体运算留在本地。原始数据、按人统计和权重均不进入发布清单。

~~~bash
export PYTHONPATH="$PWD:$PWD/../recourse:$PWD/../initial:$PWD/../envelope:$PWD/../formation:$PWD/../blend:$PWD/../external:$PWD/../content:$PWD/../content/shared:$PWD/../speech:$PWD/..:$PYTHONPATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 verify_training.py
python3 verify_quantized.py
python3 material_ieo.py "$INDEX" "$WORK" "$WORK/screen.json"
python3 training_ieo.py "$INDEX" "$WORK"
python3 assess_ieo.py lock "$INDEX" "$WORK" "$WORK/policies.json"
python3 assess_ieo.py train "$INDEX" "$WORK" "$WORK/policies.json"
python3 assess_ieo.py validation "$INDEX" "$WORK" "$WORK/policies.json"
python3 assess_ieo.py final "$INDEX" "$WORK" "$WORK/policies.json"
~~~

生成锁后应保存其摘要，再运行验证和最终组。每次重放都会核对代码、训练组、权重文件和所加载张量，评估侧不重新训练。文件保存时间测量，独立重算时整个锁文件的摘要可能不同。复算可比较模型张量与各人物分组加权后的值。输出文件以独占模式新建。两个小型资格程序只需要合成输入，涵盖未来数据干预、两项增量信息、独立稠密梯度、实际灰度误差、纯状态重读和四种媒体格式的无损回读。

首次生成训练锁时发现音频采样率计数以整数作键，经 JSON 保存后键成为字符串。比较前统一执行同一 JSON 编解码，确认唯一差别为 44100 这一项的键类型。权重、训练脚本、阈值、评分和原始数据均保持不变。训练程序为保留原版本绑定没有改动，复算训练请使用新的空目录。若已完成训练，直接从策略锁开始复核，不重复运行训练入口的旧记录恢复分支。
