# 电影问答时序在三档完整干细胞上的逐例核验

用 [提取程序](film_masks.py) 在冻结后的 78,186 问中收集所有进入候选打分器的不同输入。去重后 [19,386 条四拍掩码](weights/film_masks.json) 按字节排序，加入第五拍读出。每个尺寸在 CPU 独立实例化整个模型和同一份分时接口，核对启用前和启用后的模型指纹，走完整前向，撤销角色并核对原指纹。未用梯度或 GPU。

|模型|前向秒数|相对整数目标最大绝对误差|取整错误|恢复|
|---|---:|---:|---:|---|
|[0.1B](results/film_full_01.json)|153.04|0.00015641|0|通过|
|[0.5B](results/film_full_05.json)|694.47|0.00022126|0|通过|
|[1B](results/film_full_1.json)|1165.53|0.00016785|0|通过|

误差向上取至八位小数。三份浮点结果的摘要不同，取整后均有 131 种分值，按小端有符号 64 位保存，摘要同为 `977a4aa806fe48be65b2d856290fcd3458ae49ded45b93d95300ed66391f712e`。最大误差离半整数边界仍有 0.49977 以上。由确定性择优和相同的同分规则，替换这个打分子程序不会改变已测输入的决策。关系提议、实体抽取、选择逻辑及 HIA 图读取仍各自独立。该结论只涉及上述输入分布，没有增加独立留出集或证明增加参数量有收益。

## 复现

沿用 [三档物理打分实验](MQ_PHYSICAL_ZH.md) 的冻结源码 SRC、父模型目录 OFFICIAL 和 CPU PyTorch 2.9.1+cpu。先按 [分时实验](JOINT_CHECKPOINT_ZH.md) 准备父模型。命令从本目录运行。

```bash
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
for key in 01 05 1
do
    case "$key" in
        01) size=0.1B ;;
        05) size=0.5B ;;
        1) size=1B ;;
    esac
    python3 -I -B film_full.py "$SRC" "$OFFICIAL" "$size" "weights/stem_patch_$key.json" weights/film_masks.json weights/mq_synapse.json "results/mq_physical_$key.json"
done
```

以 [实测代码](film_full.py) 输出的源代码摘要、输入摘要、启用前后权重、取整向量和回滚为准。浮点最后几位及时间会随机器和库变化。代码另外记录计时，未把单次运行时间外推为部署吞吐。
