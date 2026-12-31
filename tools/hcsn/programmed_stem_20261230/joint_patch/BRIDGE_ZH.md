# 数学路由页与五个读出

在 [四读头](VISUAL_ZH.md) 的基础上，增加 [输入角色和路由](../quantity_bridge/README_ZH.md)。使用独立目录，W 为与前版相同的工作根。在本目录执行。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB lang.py "$W/binding" > bridge.local.json
```

[物理投影](BRIDGE.json)覆盖 2,560 个字，变更 335 位，涉及 2,200 列，5,631,995 个实际 F32 值不同。字节解码用第 56,296 至 60,184 位的左闭右开区间，小端位序。剩余 11,496 位。其他四段的字节完全相同。回退恢复视觉版矩阵。最低位幅度为 0.944144，旧区分数最大漂移 0.031252。实际读出输入端后合计检查 [4,350 个开发输出](../quantity_bridge/READBACK.json)。三组开发回放不能覆盖新的未见来源。[完整稠密检查器](five.py)另按全部层读取，对应的验证口径不同。
