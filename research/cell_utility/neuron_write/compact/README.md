# 提前退出更快，近邻失真超标

**[主判据](PLAN.md)失败。** 两次进程重拟合和独立前向的[结果](results.json)逐字节相同。稀疏法所有登记和改写均命中，16 个库中三个未过单库近邻门槛，合并后近邻 KL .021871，超过 .005。两次总 CPU 和墙时均少于同门 32 步 Adam，但不够资格声称达到同样合格质量时有加速。

[实现固定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0ea73150e136a1cfc2ff6e7772f2c1e5667c86b1)之后[独立抽样](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c7287e3fb71e50f64bdceeb5f8d134cfaf8d0830)。排除过去登记的 768 个主体，另选 512 个，33 种关系、206 种目标词。全部有可识别模板，428 个模板唯一指向该关系。9 条登记和 947 种近邻曾在此前全部输入中出现。先锁定[拟合结果](sealed.json)，再读相应改写和保护样例。主干 Pythia-14m 冻结，测试单词编辑。

| 方法 | 登记命中 / 512 | 改写命中 / 1024 | 近邻 KL | 首轮总 CPU 秒 | 复测总 CPU 秒 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 只留共同上端 | 512 | 1024 | .035445 | 75.406 | 91.537 |
| 每列保留 512 个竞争词 | 512 | 1024 | .021871 | 75.624 | 91.608 |
| 全表两轮收紧 | 512 | 1024 | .010711 | 77.484 | 95.544 |
| Adam 1 步 | 22 | 41 | .133104 | 76.260 | 91.295 |
| Adam 2 步 | 272 | 504 | .104224 | 76.913 | 91.696 |
| Adam 4 步 | 500 | 1000 | .073086 | 77.731 | 93.064 |
| Adam 8 步 | 512 | 1024 | .063093 | 79.830 | 96.085 |
| Adam 16 步 | 512 | 1024 | .056788 | 84.115 | 101.169 |
| Adam 32 步 | 512 | 1024 | .053931 | 92.397 | 112.565 |
| 直接抬高输出 | 512 | 1024 | .001169 | 69.207 | 83.693 |

各方法近邻保持 5,105/5,120，另外两类保护样本各 512 全保持。主项最小实际领先 1.029287，无拒绝。直接抬分无需训练列，最小领先 .999999046，未达到严格数值要求。所有短 Adam 均未通过完整绝对门槛。不能把不可比的质量点画成同质量速度增益。

[首轮](time.json)和[复测](time_repeat.json)分别计入共同 CPU 68.817 和 83.033 秒。主项与 Adam 32 步的墙时分别为 76.246 对 94.321、100.668 对 121.566 秒。每个库的稀疏表占 427,296 字节，另加输出列和原模型。7,680 个整网比对均首选一致，最大 logit 偏移 .00001145。单线程同机仍有并发打扰。实际费用不包括检查和跨主机传输。

## 错误能否靠更严格的门消除

[额外核对](conflict.json)重读激活的 15 个近邻，每个库内均未与任何正例出现原文、规范化词序列或模型词元完全相同。原严格门仍接受这 15 个，改写能正确选列的只有 851。若这些触发都强制保持、目标领先至少 1，无约束输出空间最小 KL 总和约 3.878，除以 5,120 为 .000757。这个下界没有排除合格解，但推不出受限列空间必定有解。[后续实验](../context/PLAN.md)分开测试词法触发和跨库冲突。

## 复验

按[上轮](../analytic/README.md)准备本机模型、登记和评估文件，使用新输出目录。时间比较要求另起独立进程重跑 run。

~~~bash
"$PYPTH" -B -m neuron_write.compact.train "$FACT" "$PYTHIA_MODELDIR" . "$FIT"
cmp "$FIT/sealed.json" neuron_write/compact/sealed.json
"$PYPTH" -B -m neuron_write.compact.run "$FACT" "$PYTHIA_MODELDIR" . "$OUT"
cmp "$OUT/results.json" neuron_write/compact/results.json
"$PYPTH" -B -m neuron_write.compact.conflict "$FACT" "$PYTHIA_MODELDIR" . "$CHECK"
cmp "$CHECK/conflict.json" neuron_write/compact/conflict.json
"$PYPTH" -B -m unittest discover -s neuron_write/compact -t .
~~~
