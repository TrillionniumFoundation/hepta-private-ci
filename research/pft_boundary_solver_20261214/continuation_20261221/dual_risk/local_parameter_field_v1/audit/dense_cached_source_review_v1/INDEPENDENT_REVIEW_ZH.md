# 真实 dense 缓存程序的独立静态审阅

结论：在声明的有限缓存和 F64 诊断范围内，没有发现阻止冻结的具体公式、预算或门槛错误。只读六份源码/协议及清单；没有运行准备检查、真实求解、模型或新数据。结论不表示真实 33×50304 任务已通过。

绑定 SOURCE_MANIFEST.json：d3b63e87e9680f6377d88880dfc4774fcf84038c255b7c7b6e267aae9bc15754。
六文件 SHA256 与该清单逐项核对：dense_core.py 77a46753cc9e2696974b7411767a38b76603912f536e09cd808cc932aaf6666a；independent_check.py bfbc4348029d4788f2fb1d5fea1e4bbff953956269896d6b65bbd89f42a1652f；run_cached.py d2fcf323150f7622d55427678c6978556edc2a4c323012ea1dbeb0b7ba9ec919；prepare_checks.py 1d05f4ee8a0a0a38baa3dc89d2b85a74088ad5f3c7be695ceb4b1bf6277e57e9；PROTOCOL.json 235938fd81757afff16f870592d85c7414e0d4583a4a21b33b6ee2ce35fe3320；PROOF_AND_SCOPE_ZH.md fe29d917e7c8a65b6c7a9901ecedfedbb77fe0808f7741acd840abb2d62f95bd。

## 实质核对

1. evaluator、独立 F64/F32 statistics、rival-margin 构造均在开始前 charge。一个 Budget 包括早期 scalar/gauge 与后期 dense 检查；普通调用最多 488，总调用最多 512，预留 24。失败尝试计费，调用前写 PROGRESS。512 是完整函数次数，不是内存扫描次数；函数内多次 logsumexp、逆乘、投影、复制和能量扫描仍有实际成本。
2. 96/108 秒是调用前协作检查，不能立即中断已经启动的算术。外部 120 秒硬限额仍须执行，导入、校验、序列化也占总时间。源码无自动重启路径。
3. q>0、完整 F32 logits/hidden/标签、FIELD 与 alpha 都绑定。Hessian 逆 t=1+λqp、δ=Σp/t，在实数概率归一化及 λ≥0 下分母严格正；外层 q 与 τ=λq 正确。F64 归一化和 exp/log 未作误差包围，报告仅为诊断。
4. 强凸残差距离 q||r||、CE 梯度及 1/2 平滑界方向正确。诊断区间跨界时保留模糊状态；固定回溯与备用梯度计费。数值下界不是严格实数最优性证明。
5. gauge 的 a(e_y−1/V) 在实数下保持 CE，能量因子 1−1/V，自身子空间乘子相应缩放。子空间与 full dense 下界分开，没有把子问题最优值当作大空间下界。浮点构造/转存未保证严格零和；max_row_sum、表示能量差和独立门均保留。
6. 定向存储仅一次：目标向上，允许竞争列向下；scalar 竞争列保持原值。有限正确舍入 F64 加法的相邻值包围是方向论证前提。转存必须有限并逐位 roundtrip；保存后重新算原坐标能量、完整 F64/F32 概率、驻点和 gap。极端指数差下 F64 差未必等于两 F32 数的精确实数差，实际 roundtrip 和保存后复算不可省略。
7. 混合和存储没有搜索门槛。严格缓存 loss/path 以及预定数值驻点/gap 门未按结果放宽。relative_gap 下限 −1e−10 是浮点诊断容差，不能称为允许负值的严格数学对偶间隙。
8. 一次同 profile scalar、一次 dense、失败状态和成本由 driver 顺序控制。科学成功仅指预定训练缓存门；没有实际生成或总体分布验收，新全向量振幅不得继承旧 G=17 或 IID 保证。

审阅没有增加测试、读取真实 teacher 数组、修改候选或冻结源码。
