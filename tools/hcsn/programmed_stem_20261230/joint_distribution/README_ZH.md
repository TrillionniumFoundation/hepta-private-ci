# Hepta HCSN 双状态基座离线实验包

可用 Python 3.12 与 NumPy 重建两档 F32 模型，比较两次直接编辑，并在 CPU 上按地址执行真实稠密前向。用于复核矩阵、状态、语言提示和控制字。此包没有联网、桌面或手机权限，也不包含完整 HIA 编译器和外部自然语言构图程序。

## 先运行一个编辑实验

解压后进入本目录，在安装 NumPy 的环境执行以下命令。以 x86_64、NumPy 2.3.5 为实测参考。首次运行使用 CPU 单线程。默认不导出大文件。

```sh
export OPENBLAS_NUM_THREADS=1
python3 -B run.py --tier 05 --edition 1 --cue 找回 放回 discounted 新增
python3 -B run.py --tier 05 --edition 2 --cue 找回 放回 discounted 新增
python3 -B run.py --tier 10 --edition 2 --address 0 75051 76287 163839
```

- edition 0 为原版。1 在第 29 层写入 713 个词形与 512 个状态字。2 保留原先压缩区，新增 28 个词形，调整可用空间中写入和移除所代表的增减。两次修订之间改变 1,004 个符号，分布在 84 行。比较 storage_change 中的 IN 和 OUT。数值 1 表示加，2 表示减。这里仅演示可用空间语境。
- cue 先重建第 29 层的 out.weight，再用两次连续状态更新和该层的读头投影读取全部符号。词边界匹配由宿主完成。未收录提示可以返回空列表。address 额外逐层读入所有稠密张量计算指定地址。非法层标签返回 null。每组地址一起做，避免重复构建。0.5B 每层宽 2,048，合法地址 0 至 61,439。1B 每层宽 2,560，合法地址 0 至 97,279。第 29 层新增区从该层第 811 行到 2,047 行，均从零起数。
- 默认校验每次补丁文件的摘要。可在 run.py 加上 `--export-layer out.f32` 将当次第 29 层的完整新矩阵另存为行主序小端 F32。文件必须不存在。保持父版的其他矩阵不变，选择版本即可回退。导出单层没有改变父版清单。未提供任意第三方模型的编辑功能。

## 核对全量权重

```sh
python3 -B restore.py
python3 -B replay.py
mkdir new05 new10
python3 -B restore.py --tier 05 --output new05
python3 -B restore.py --tier 10 --output new10
```

前两条不写大文件。后两条分别将原版导出到空目录，需要支持硬链接的文件系统。完整坐标各 503,687,196 与 996,692,508，未去重约 2.02 GB 与 3.99 GB，复用相同不可变块后约 569 MB 与 1,020 MB。建议可用空间大于 2 GB。不要原地写入共享块。压缩包携带编译所需的位图、系数和算法，每个输出文件可复现。它没有存放 6 GB 的独立知识。合成矩阵有低维约束和重复行，静态可读容量分别只有 215,040 和 340,480 字节。

[导出实测](EXPORTED.json)是在两个独立临时目录各做一次真实完整导出，逐字节核对 5,264 个块和两份清单后释放临时副本。每个分块先读回核验。10 个独立临界点需要精确乘加重算。运行时自动判断。跨平台的指令、舍入或库版本变化仍可能导致校验失败。程序遇到不符立即停止。REPLAY.json 给出三个版本的第 29 层摘要和第二版的稠密探针，GRAFT、REVISION、DENSE、DENSE2 记录工程环境的实际补丁结果。

## 能力边界

这是直接写权重的可寻址研究模型。配合仓库内的宿主构图器和 HIA 数位核，首轮独立合成题 180 道答对 18、答错 9、弃答 153。四步和五步共 56 道无一答对。与 0.5B 相比，1B 对这项任务给出相同答案。扩大参数没有在这组题上带来推理收益。二者均不具备开放式对话和任意设备控制能力。

[证据目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/hcsn-programmed-stem-20261230-fb8d37/tools/hcsn/programmed_stem_20261230)中的 joint_scale、joint_portable、quantity_language 与 quantity_challenge 提供工程实现与复验记录。在仓库内运行本目录脚本时，依赖直接从相邻目录读取。
