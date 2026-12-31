# 首次异步双角色留出和 HIA 二进制实跑

[初始冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a5f32a0e74d06c8c6abd3b0824c5c6353bb320a9)后取该提交号生成一次新面板。657 串，含终端共 224,004 个时步。[实测](bind_fresh.json)以同一个输入 SHA-256 绑定 Node、NumPy 和原生 HIA。二元主项 128 个四元组中 512 条，缺角色 33 条，越界 112 条。以下列出**未加外部规则**的判定。

|模型|二元正确|缺角色拒绝|越界拒绝|总正确|
|---|---:|---:|---:|---:|
|HCSN|512|33|0|545|
|同核但 ready 每步重置|0|33|96|129|
|逐角色指数平滑加仿射|384|33|0|417|
|四标量门控|512|33|16|561|
|平滑再相乘|512|33|0|545|
|两槽保存末值后相乘|512|33|0|545|
|双头注意力|512|33|0|545|
|去位置注意力|332|33|0|365|

应用相同的外部规则后，所有越界样本按定义被拒绝。HCSN 的激活交叉项实测给出相对普通仿射对照的 128 条净增益。冻结 ready 的二元零分来自正负项对消。HCSN、两槽、注意力等方法在二元题相同，不能据此选择更大的模型。最小有符号间隔 HCSN 1.75708×10⁻⁶，注意力 0.6654，分数标尺不同。最长输入含查询 724 帧，两头显式 KV 共 23,168 字节。HCSN 核 8 个 F64，另有四个 θ 数值，合计 96 字节。两数均不包括权重、宿主开销、游标或语法状态，不能推出一般注意力必须存储这么多数据。

## 原生与宿主边界

固定 [主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7df9370e0c632f2ddf4288cd02ab5cccf7231c2b)的 8 件文件及 [Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8)的 76 件，逐件见 [清单](bind_sources.tsv)。桌面 CPU，Linux x86-64，Python 3.12.3，NumPy 2.3.5，SciPy 1.16.3，Node 22.24.0。第一次缺少 pyproject.toml，编译器按安装目录寻找 ABI，读取失败。补入同一提交的源文件后两次新建目录得到相同共享库摘要 8c77d9d3，未跳过编译器实现标识或参考源校验。[构建摘要](bind_build.json)包含明确的声明范围。

每帧调用 HIA 的 boundary 与 ready 各 4 次，另对 θ 的四路相同接口各 4 次，实际 16 次。全部 3,584,064 次原生导出用于仿射运算。非线性系数、归一化、读出和输入校验在宿主端。两个后端分别经过 NPZ 序列化和加载。与独立 Node 的终端分数最大绝对差均为 8.327×10⁻¹⁷ 以下，终端离散判定无分歧。后端身份不同，数值权重相同。没有比较每一项中间状态位串。

## 复核

在有编译工具、以上三个运行库和两个固定源树的环境，MAIN、HEPTA 均设为对应仓库根目录，OUT 设为全新私有目录。Python 隔离模式需能导入 NumPy 与 SciPy。实跑分开执行了同一命令组中的各段，独立核验了 build 和 check 入口。run 是串联命令，尚未另行整串重跑。

```sh
sha256sum --quiet -c bind_native.sha256
python3 -IB bind_native.py check
python3 -IB bind_native.py build "$MAIN" "$HEPTA" "$OUT/native"
python3 -IB bind_native.py run "$MAIN" "$OUT/data" "$OUT/native" > "$OUT/result.json"
```

独立生成过程见[方法与边界](bind_holdout_zh.md)。演员意图、输入噪声或设备真实性未由该程序检验。
