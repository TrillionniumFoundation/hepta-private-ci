# 1B 直接权重的十段共存版

保留[六段版](README_ZH.md)并开放 ten_parent 和 ten_linked 两种加载选项。十段指同一权重中装入的可读字段数。十段不代表十种已经合格的通用能力。第七至第十段依次对应[原媒体头](../joint_signal/README_ZH.md)、[第二发声头](../joint_patch/DUAL_ZH.md)、[有限数学程序](../joint_patch/ALGEBRA_ZH.md)及[七角色源核对参数](../joint_guard/README_ZH.md)。各任务仍有各自的宿主。这里仅检验交付版本，采用与否由单独的实验决定。

在旧九个依赖文件之上仅增加 TEN.json 和 ten.b64。后者含换行 1,401 字节，解开为 16,840 位。两个新版本相对于各自的六段前代，只替换第 34 层读出权重，在其 71,680 位目标页的 [25248,32736) 与 [61464,70816) 补入四段。保留 [32736,35840) 及 [70816,71680) 两个零区。与最初的 1B 种子比较有六张矩阵改变。新旧版本权限均为 DENY_ALL。

按[原说明](README_ZH.md)准备 Python、NumPy、可硬链接的空输出目录与可选基础清单。在本目录可运行下列命令。若不比对最初 314 项未变的张量记录，省略 --original 即可。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for v in ten_parent ten_linked
do
  mkdir -p "$W/export31/$v"
  python3 -IB model.py "$v" probe --output "$W/export31/$v.u8"
  python3 -IB model.py "$v" export --output "$W/export31/$v" --original "$W/joint/10"
done
```

每版 996,692,508 个 F32 参数，996,495,360 个非零，320 个张量。3,208 个 NPY 文件含头共 3,987,180,656 字节，850 种不同的文件共 1,099,137,296 字节。这些数字描述物理构造，重复基底并不提供相同数量的独立知识。每版实际落盘，按张量重读并核对字节。相对于各自直接前代，第 34 层读出矩阵占 20 个分片，其余 3,188 份逐字节一致。隔离目录仅复制上述十一件输入，重建的两套清单和投影与首次构建一致。第 34 层 2,560 个地址符号均与原物理页相同，最小绝对分数 0.944144。投影使用同一权重基底的等价算子，顺序全网与独立盘读须另验。[结果](TEN_RESULTS.json)中 actual 为实际导出，isolated 为独立重算。
