# Adam v2：执行前修订复核

本次仅字节/源码差异检查，0 scientific import、损失、梯度、投影、RN32、head 或 solver 求值。

实际 worker v1→v2 的完整 unified diff 与保存 REVISION_FROM_V1.diff（4971 B，fc6c8022ff298cf5cf50499804f3aa4b1e32721c7718ed3fca3c56c376116860）逐字一致。全部12数据、source bundle、9个source-object pins不变。方法只添加v2原字门/计数/失败成本说明；entry仅替换worker和protocol SHA。

两臂实际 W2/b2 数组构造后逐392个存储字与已有纯整数 exact_f32_lift_bytes 比较，位置在任一actual head之前，正常/次正规/正负零都被原函数覆盖。未新增head。分别增加两臂argmax扫描与target比较计数，并于完整结束时对固定mask导出的总数核对；原7515仍为candidate保护子集。completed-block成本范围已在method与result声明。

worker 25914 B / 923d0484b2de14205d50b8d443edd3f609c42c0a18239e2df8433e931afea669
protocol 7648 B / 52b11cd3c961a3da2c2acf40e666dc81b236dd4098a063a78163883f49265ac4
entry 3185 B / a365214abefde31550f54ba030291e3f2592c3c90fe80fcb403fe4266b6a2738

结论：v1独审指出的有限参数提升和计数缺口已修正，未改变数学/初值/1000更新/唯一候选/4576头/原保护集或资源。有限字门不证明全域FTZ/DAZ；原OOS/NDU/部署边界不变。本复核不替代单独venue准入。

