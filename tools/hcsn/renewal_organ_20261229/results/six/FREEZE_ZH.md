# 整句识别锁定

[权重落盘版本](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7e70e9b864f159527bf0f1fffe44c57dd7a2bb04)。[开发选择](SELECT_ZH.md)、[比较计划](PLAN_ZH.md)、[抽样细则](HANDOFF_ZH.md)均在本次预测之前提交。按 hdiff4 对 ediff4 的整句完全正确比较。两组各自的逐句与说话者等权平均均须提高，合并两组的说话者整句净变化双侧精确符号检验须小于 0.05。按实有 2,040 条与把缺项算失败的 2,100 条分别判，两者都必须通过。初始、四次修订后的净变化和显式时长只用作附属对照，不用于替换主比较。

[波形摘要](wave_pool.json)来自独立配对器。2,040 条中缺 2 段波形，仍占据原位置。合成组 100 条，机读回只作为单独结果。全程 CPU，数值计算固定每进程单 BLAS 线程。一个进程执行两路的第 0 和第 4 轮，另一进程执行独立时长对照。相同路径的两份读出共享特征。报告进程 CPU 和墙钟，计时不含制备声学帧、载入权重和保存。

[预测](six_blind.py)进程不加载配对器、评分模块或答案。先以 [合并程序](six_seal.py) 重开并绑定两批预测、逐数组及合并字节串。合并顺序为每条样本、每个模型、每个词槽，模型依次为 hdiff4、ediff4、hdiff0、ediff0、duration，均为小端 int32，失败为六个负一。发布摘要后才调用[评分](six_judge.py)及[第二实现](review/six_second.py)。两套实现用双尾枚举与两倍较小尾概率分别计算主比较，若不符则退出。

重放时将 [lombard](../lombard) 下的 grid_stem.py、grid_sound.py 和 grid_catalog.py 与本目录、review 加入模块路径。用经核对的原始父权重和媒体生成私有输入。heads 参数指向包含十个 NPZ 与 readouts.json 的文件夹，ctrl 参数指向包含 duration.npz 与 control.json 的文件夹。只读这 11 份使用 np.savez 构造的原始权重，关掉 pickle。预测程序的参数和代码摘要列于[冻结表](sources.json)。除权重外禁止将逐行材料和含识别信息的日志推到分支。
