# 视频 V2：具备输入因果路径的真实 HCSN 未来帧过程

本阶段完成两个固定 seed、两种模型共四次真实训练，并得到可继续生成的已训练
HCSN 视频状态。四臂都通过已冻结的早期输入帧、时间顺序干预、state-only replay
及重新加载资格。HCSN 两个 seed 均低于复制末帧的测试 MSE；MLP 的总体 MSE 更低，
梯度更新时间也明显更短。上述两项结果同时保留。

它闭合视频 V1 中“选中 step0 或没有有效早期输入路径”的本阶段候选缺口。V1 的
原结果、失败和旧 adapter unavailable 标识保持原样，不能将新结果追写进旧资格。
本版获得新的有效视频候选，接入共享 owner、跨 OS 事务恢复及四模态 NDU 调度仍
分别需要真实接口资格。图片/语音/视频 MSE 不被直接解释为同一尺度的 NDU。

## 固定数据和模型

在解码像素前冻结 34 个新的 DAVIS captures：21 train、7 validation、6 test。
每capture固定前24张JPEG，共816张；转为32×32 RGB，以4帧context预测4帧future。
每capture17个重叠窗口，对应357/119/102个窗口。统计比较以6个完整测试capture
为单位；重叠窗口不作为独立样本。V1使用过的capture与既定第三方排除项均未进入
这批固定选择，所有选择及其来源见 CAPTURE_SELECTION_V2.json 和协议。

读取固定的官方 DAVIS ZIP 字节范围，保留 central directory CRC、大小、SHA、
来源URL及ETag。三个实际下载尝试分别完成505、309、2个JPEG，前两次未完成
原始退出记录继续保留。没有重新选图，也没有下载整个1.96GB archive。完整收集
逐项核验816个唯一文件后才解码，三份NPZ连同manifest共2121193字节；实际JPEG、
NPZ、权重、snapshot和生成帧留在私有输入/产物目录。数据许可仍为官方CC-BY-NC4.0。

HCSN按4×4 RGB patch构造64个空间cell；每个cell处理4个context时间事件，并用
自己的3个已预测patch继续状态。input为48个居中像素值加2个坐标，width16、2层。
head读出真实HCSN状态，采用 `clip(last + 0.1*tanh(delta), 0, 1)` 残差预测。
零head初态严格等于复制末帧，随后训练产生非零残差。64个cell没有额外的跨patch
状态通信；latent时间步不被标注为视频秒数。

MLP采用相同patch输入、残差输出与零head初始化；两臂在每个seed中共享固定训练
window抽样顺序。所有臂各400步，batch8、AdamW学习率0.001、weight decay0、
gradient clip1。候选checkpoint仅为0/50/100/200/400，validation MSE最低且同分
选最早step。四臂选取全部seal后才读取test数组，step0始终是合法候选。源码读取
顺序与seal已复核，未另行声称存在独立OS级test文件访问审计。

## 实际测试结果

| 模型 | seed | validation选中step | test MSE | 梯度更新总秒数 |
| --- | ---: | ---: | ---: | ---: |
| HCSN | 2993 | 400 | 0.009725623137 | 9.567086 |
| HCSN | 2995 | 200 | 0.009829453986 | 8.410609 |
| MLP | 2993 | 400 | 0.009559629193 | 0.945423 |
| MLP | 2995 | 400 | 0.009513757852 | 0.957320 |
| 复制末帧 | — | — | 0.010498451035 | — |
| 截断的常速度外推 | — | — | 0.026363229798 | — |

两seed平均后，HCSN对copy的MSE差为−0.000720912474，六个测试capture全部改善。
MLP对copy的平均差为−0.000961757513，同样六个capture全部改善。MLP在五个capture
的seed平均MSE低于HCSN，libby上HCSN更好。按两个对应seed，HCSN梯度更新时间
分别为MLP的10.119和8.786倍；这不是整套系统延迟，也不是跨硬件普遍比例。

| 测试capture | copy MSE | HCSN两seed均值 | MLP两seed均值 |
| --- | ---: | ---: | ---: |
| bmx-trees | 0.015685219 | 0.014959075 | 0.014925711 |
| car-shadow | 0.005306253 | 0.004805986 | 0.004541224 |
| dance-twirl | 0.009797066 | 0.009179567 | 0.008915825 |
| horsejump-high | 0.006730728 | 0.006132314 | 0.005800287 |
| libby | 0.010041052 | 0.009267981 | 0.009531657 |
| scooter-black | 0.015430390 | 0.014320309 | 0.013505458 |

六capture、两seed是本次有限验证范围。功能门只检验真实输入与状态的作用，不
推导语义理解、全模态泛化或foundation model规模上的性能结论。

## 输入、状态和成本资格

所有选中checkpoint均大于0，实际task-active参数组变化，4个context帧的输入
绝对梯度均大于预声明1e−12。保持最后帧不变、只reverse或swap前三帧，四臂的
输出变化都超过1e−8。HCSN两seed的past-reverse最大变化分别0.01207376和
0.01073305；past-swap分别0.08223185和0.05617699。移除neural state也改变输出。

重新加载选中权重、从实际snapshot继续、以及同一OS内新model对象的state-only
replay，实际最大绝对误差均为0。恢复过程没有再次接收原始context。这里明确为
新model对象资格，尚未把它称为全新OS子进程恢复。

| 每单样本4帧预测的实际计数 | HCSN | MLP |
| --- | ---: | ---: |
| allocated/optimizer参数 | 6656 | 6328 |
| task-active参数 | 6112 | 6328 |
| dense MAC | 2193408 | 762880 |
| 根神经调用 | 8 | 8 |
| HCSN cell events | 448 | 0 |
| logical state bytes | 28672 | 17408 |

HCSN末层gate/out共544个参数不连接本任务head，但对应计算仍执行并计入资源。
零head时其输出等于copy，也不能把已经执行的神经计算退费。dense MAC不包含
非线性、扫描、I/O与其他管理工作；表中计数与训练梯度更新时间分别记录。

## 执行与独立复核

优先查询HeptaRuntime云路由：当时Colab sunfo/tomas显示ready、qiqian为busy，
Kaggle三账号为HTTP_ERROR。已安装private CPU600契约只有1个affinity CPU，与
已冻结视频2 CPU协议不匹配。此次科学实际执行在ROG，不能记成Colab成功。

实际环境Python3.12.3、Torch2.9.1+cpu，affinity[2,6]、Torch线程2、interop1、
每进程AS2GiB，整个ROG进程树cgroup上限2GiB、峰值405450752字节。科学子进程
总计24.437229秒，内部报告22.336470秒，含所有打包的transport为24.716656秒。
各字段覆盖范围不同，不能用内部报告代替完整实际墙钟。

原科学job为1a2c2004190-49c7-16709，authoritative succeeded/exit0。独立artifact
检查验证7个ZIP CRC、59个公开成员、18个源与4个数据身份、20个checkpoint和
4份state snapshot。第二份独立审查重新计算20套validation和6套test矩阵，检查
全部4×400条更新记录，最大汇总浮点差6.94e−18；没有重跑模型、训练或媒体解码。

主要原件身份：

- 像素前源冻结：43153f1f7fa3eda6c5dfeb88c379ea67dc2834f8902cb688aa9d29be67b59305。
- 实际运输source：e2e6d62180c56fa607b1011ce69faf393362ce1f3931b31b8c2a1b61433b430c。
- 完整QUALIFICATION.json：703714字节，f8b10b1d8d60f05ecc9b7e47466ab2376921022e043c3901801d6dde77a7c6ac。
- 完整公开ZIP：552420字节，3b0de48d00dad8d7bcbd44ae3a3da7251b33c8be84be4c32f3e766f5d915b690。
- 独立复核：18654字节，e93dae60acf64fc9c7941a9ce7ba12b5af54c6fd74fd55a8d6f4ae4ccb79dc64。

发布清单绑定源码、原始结果、汇总、路由、下载失败、采集和解码身份。实际权重、
输入与输出媒体仅在私有产物目录；完整原件的路径及摘要在manifest中保留。
