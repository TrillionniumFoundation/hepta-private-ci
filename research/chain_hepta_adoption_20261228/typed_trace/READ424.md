# P421 同树集成回放

**[已验证]** 离线计划交叉核实 P421 的 108/347 个库测试结果及 P392 的六项集成回执。**[已实现]** replay424.py 为唯一新增原生运行文件，重用两次验证原有程序。plan424.json 是计划及依赖复核结果，新集成通过数量需以实际运行回执为准。

固定提交 fafda0b3fd1d593c5483574316be414ce3ef801f，neuron 的 src 树为 b4f371b24ff93f8bbd0d25852c62f5e3b48079d4。使用原 P421 的建树与输入校验，再以 P392 的恢复逻辑取得四个未修改的集成测试入口、20 份内嵌夹具。单独编译非 libtest 形态的 neuron rlib，检查源树、54 项编译输入、前后库映像和每个测试目标的源码与依赖摘要。沿用原 P366 限额、一核、低优先级、禁网、只读依赖和临时构建目录。不会重新运行 P421 的库测试，也未加入任何研究扩展。

| 集成目标 | 目标中登记 | 本轮选择 |
|---|---:|---:|
| hcsn_pen_phase | 4 | 2 |
| hcsn_shadow_readout | 7 | 1 |
| hcsn_qvi_golden | 4 | 2 |
| hcsn_qvi_trained_predictions | 1 | 1 |

P392 的 19 个集成键是历史目录分母。本轮直接检查四个目标中的 16 个键，运行其中 6 个，其他 3 个集成键不在编译目标内。如果全部通过，同一固定源树可合计 108+6 个不同键；347 个库键和历史 19 个集成键是不同口径。不得把在 P392 上跑过的同名键再次累计。既有训练样本仅作固定开发输入重放，不增加独立样本或训练。

## 运行

只在原获准临时机环境中，新增 replay424.py，沿用 P421 的 11 个运行文件及 P392 的 replay392.py、fixture_ids.json、resupply.py、hcsn_pen_phase.rs 和 supplement/。只读来源，输出至新回执文件。

```sh
python3 -ISBO replay424.py "$P196_ROOT" "$TARGET321" > native424.json
```

## 复核

```sh
sha256sum -c SHA256SUMS
python3 -ISBO replay424.py --plan | cmp - plan424.json
python3 -ISBO replay424.py --verify "$RECEIPT"
```

验证完整平铺目录需 typed_trace 的旧核验依赖与 native392.json，再加 native421.py、plan421.json、native421.json 和本次脚本。当前工作区也可从 work424 直接运行，在同级 bundle415/typed_trace、work421 与 recap421 查找原件。离线复核不需 Rust、模型或私有增量包。验证器逐项检查返回值、登记摘要、通过名称、执行时长存在及原始标准输出，再比较旧版聚合结果。仅将训练预测报告的 seconds 单独剔出数值对照，额外标注其余数值是否完全相同。原始运行失败时应保留失败回执。
