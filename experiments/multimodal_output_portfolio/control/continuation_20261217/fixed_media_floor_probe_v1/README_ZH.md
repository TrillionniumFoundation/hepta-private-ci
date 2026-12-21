# 固定媒体64+64诊断

这是一份尚未运行的纯数据程序。它读取原始θ₀及已验收半步d082的独立叶质量，完整计算64个STOP比较和64个五动作floor外松弛上界；所有κ、原三law、训练context和物理索引不变。

执行入口为 fixed_media_probe.py --input <绝对INPUT.json路径> --input-sha256 9f592281d5d9274f38e792717957053d97f640a8def6049a42779d5b59757ea7。ROOT先将PROCESS列出的7个精确文件置于新平面input目录，cwd置于新的work目录；程序独占创建fixed_media_floor_probe_v1，绝不写旧目录。数据文件中的历史路径不打开。

5数据1,256,496B，source27,930B、INPUT9,182B，首遍总1,293,608B，两遍2,587,216B。工作8CPU/12wall，发布总10CPU/18wall，AS512MiB。仅标准库，Linux CPython3.10–3.14；不需要Torch/NumPy/SciPy或原神经数值环境。

两输出为OUTCOME.json与MANIFEST.json。正常科学负结果保持exit0；输入/资源失败保持exit1并保留已完成前缀。硬杀或早期入口失败可能只有外部终态或已有文件，不能伪造两文件完整。

U<κ只排除同组固定媒体下满足floor的策略；U≥κ不证明真实共享参数、同策略四模态、三law共同可行。纯STOP也不满足floor。这里不是NDU/fee/Q32诊断，不生成新θ，不改变79/96或θF=null。

作者与peer只静态写读。ROOT独占执行和Git ref；原joint功能失败与原UNKNOWN保持原结论。
