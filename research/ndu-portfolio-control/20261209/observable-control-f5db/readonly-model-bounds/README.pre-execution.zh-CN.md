# 两个固定生成器的只读参数界

`read_bounds.py` 读取已经封存的原ancestor MODEL.pt与candidate1801 FINAL.pt，输出每个已执行generator字段的min/max/maxabs，以及每个Linear的精确有理数 `fan_in*maxabs` 行L1上界。只使用 `torch.load(...,weights_only=True,map_location="cpu")`，从先验固定SHA核验过的同一字节串加载；没有不安全反序列化回退。

程序不构造模型、不调用encode/core/decoder、不运行autograd或optimizer，也不生成创新。原checkpoint含Adam payload时只随安全加载读入，不创建optimizer或恢复其状态。运行前后比较实际CPU全局RNG状态。结果不输出私有权重数组。

## 身份链

原ancestor完整state的SHA是 `7c740314…`，不是导入后完整模型的 `c6bdc064…`。原导入程序会以seed0初始化三组新controller heads；固定shared+STOP不用这些heads。为保持0构造、0RNG，本程序从已经封存的RR FROZEN.json读取原导入回执，核验原完整state、排除三组head后的 `d889b537…` generator，再按原规则精确转CPUfloat64并核验 `31e428b4…` generator。它通过原回执连接到已资格的c6bd模型，不假称重新计算了其新heads。

candidate1801直接核验完整model SHA `c4b12b98…`、120步和原run_id。两者需要相同的width32/depth1/dual/direct配置及所有执行字段。除被明确排除的三组unused heads外，全部generator字段都会产生聚合界；raw字段中的buffer不会漏掉。

## 后端记录

结果记录实际Torch版本、git_version、CPU capability、编译配置，流式hash已安装的CPU/Python动态库及可用随机实现头文件，并从实际LayerNorm安装源码AST读取默认eps。记录wheel RECORD的hash。只有这些信息与官方exact commit实现相符时，后续分析才可使用相应normal算法性质。

本步骤不声称已证明Gaussian支持界、PRNG内部终止、原生函数ULP误差、旧law所有guard都通过或模型的完整totality。有限公共输入NPZ的支持界另行只读；这里仅处理固定模型和安装后端。

## 已授权独立运行入口

Root已授权在正式主门完成后执行本项0forward读回。该授权不包括修改已结束主门、其候选或统计额度。由runtime另封源并在独立输出目录执行：

```text
/home/qq/.venvs/rocm10/bin/python read_bounds.py
  --frozen /home/qq/HeptaRuntimeTasks/ndu-rr-constrained-training-b388-ai395-v2/freeze/FROZEN.json
  --output <新的独立读回目录>
```

脚本只创建一个新RESULT.json；既有输出目录会拒绝。这个入口在本地仅通过AST和无Torch函数检查，尚不把实际远端执行写成已完成。
