# v3 SSE 独立源码审查

审查者 ndu_math；只读源码，无模型、native、目标读取或优化器执行。审查通过，可冻结三源后启动唯一 synthetic 小资格。真实更新仍须等保存结果独立复算和实际 binding 准入。

## 固定源码

目录 rog:/home/qian-qi/work/ndu-supervised-sse-93254713-20261227-v3/source

| 文件 | 字节 | SHA256 |
|---|---:|---|
| supervised_terminal.py | 9342 | bebda1936a1dca786368a60c256cc8d72ca3a205d96d22edee346e169634c8ff |
| qualify_terminal.py | 14035 | c59b7cd01c93dc92e71c605d10a729d43257025765a225fbc5d5eb88369341bc |
| PROTOCOL.json | 710 | 5eff4297797edfc9144aee8fbfa24ad3fd564d5b98f8d0c623e4a890a72128ac |
| 原 neural_media_codecs.py | 7793 | 434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f |

## 数学审查

原 codec 是平方误差质量。令 d=(a*z+b-target)/D，v3 定义 q=1-sum_missing(d*d)/N，导数 -2*a*d/(D*N) 正确。N=3072,16000,12288 为完整长度；a=127.5,32767,127.5；b=127.5,0,127.5；D=255,65535,255。缺失区求和等于完整误差的前提是所有可见锚点与真实目标一致，必须由实际 binding 检查。PCM 目标 -32768 合法但连续输出不能达到它，不能改分母或截断目标。

文本四标签正确概率梯度 p_y*(I[j=y]-p_j)/4 正确。联合值 mean(q)/2-tau*log(mean(exp(-q/tau)))/2，tau=1/32，导数 1/8+w_i/2 正确；梯度非负且和为 1。文本概率与归一化 soft-min 属于新目标，不等同于原 UTF8 编辑距离与 min。效用、费用和标签不得一起学习来自评分。

## 资格与局限

固定 388 个非零输出坐标，两步长 2^-13、2^-14，共 776 组差分，加 8 组联合差分。所有正负标量、输入身份和联合正负输入均保留；完整输入和中心全部 output bars 为 npz，中心质量及其梯度写入 RESULT。NumPy 标量显式 JSON 规范化正确。源码 manifest 执行前后复核；新输出目录，不自动重试。

calls 只计 evaluate 包装器，另有直接 joint_quality 检查和一个 exact_endpoint evaluate。实际成本不能用这个数字代替总体计算成本。小资格每数值模态只选 4 个位置，实际完整掩码 768/8000/6144 仍须另作 binding 准入。

小量化检查用 SCALES*z+OFFSETS 与 np.rint；原 RGB codec 用 round(127.5*(z+1))。F64 运算序可能影响临界舍入，因此这是连续公式核对，不是整个 codec 的严格误差界；真实 helper 必须按原顺序核码。

v1/v2 L1 结果不可追溯改为 SSE；容器重建使未发布的原本地档案不可读取，应只保留已返回工具证据的范围。v3 的 rog 原档是独立的新版本。

实际更新条件：小资格及保存 FD 独立复算通过；真实开发样本完整 binding 通过；旧 23 blocks 冻结；新 11 blocks 仅固定 1/16 一次更新；不搜索或重新对齐；分别保留连续 NDU、原 hard SSE/文本解码评价、两 owner 各自静态基线，以及训练 rollout/绑定成本。该条件不宣称一般语义能力、硬梯度或全局最优性。
