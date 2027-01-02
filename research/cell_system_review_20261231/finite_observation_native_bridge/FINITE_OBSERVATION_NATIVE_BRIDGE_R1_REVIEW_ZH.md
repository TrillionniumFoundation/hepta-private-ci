# 有限观察 native 桥 R1：admission workload 绑定增量独审

本增量仅审 R0 后两个文件：transport.py Git blob 421fe1eaf3cbc00eca1a3daaec66dee14dbf5ec5、test_bridge.py Git blob 53bf9a67bb6abd8ad19c56272fcc130f33aa5199。bridge.py 仍为 9ec5ab8e53929007decd242cf2478c4840bdc0d4，原 compiler/raw/layout/adapter 仍固定 d9510860b5238cfa7aab6b9f272104bfba8c4d4d。R0 完整独审 blob 为 1e885d0c794147f52fc9990895129ddb6851de71。

**增量解决了 R0 “protocol 未绑定 constructor admission 输入”的说明缺口。未发现必须修改的新增逻辑。** 本人只读，不执行 HIA/native/provider、模型或机械测试。作者报告 R1 host 机械测试 10/10；本人读到了新增负例及原适配器，不把该报告记作独立运行。

admission_workload(request) 从同一已完整验证的 BoundRequest 确定三个 case：原 config/query/before 的成功 0、只改 config magic 为 BAD! 的拒绝 10、只改原 header offset 32（p_q16）为 D+1 的拒绝 11。该 offset 与原 raw.pack_config 的第八个 u32 字一致，未放宽原数学域或舍入参数。arguments/expected 的结构与原 qualify_native.py 向原 NativeIntegerBellman constructor 提交的结构一致。

freeze_protocol 现在纳入完整 canonical workload 加换行后的 byte length/SHA256；invoke_once 在唯一 owned 调用前，与原 adapter 用 save 写出的 ADMISSION_WORKLOAD.json 逐字比较。原 adapter 自己的配置、验证、image、owner、调用和结束流程未变。负例用 fabricated native 对象和错误实际 workload，断言 invoke 未调用且 binding 目录未创建。

调用资格仍分清：正确路径的 constructor 为 baseline/candidate 各三次 admission，之后最多一次新的 owned 调用，总计最多七次。实际 workload 的这一重核发生在 constructor 已返回之后，因此错误 workload 可以阻止接下来的 owned 调用，不能倒推“此前六次构建调用没有发生”。真实执行入口必须在 constructor 前就使用已冻结 admission_workload(request)["cases"]；若重核失败，保留原 build/admission 记录与费用，报告 owned=0、build 按实际计数，而非笼统 native=0。

R1 不改变 R0 的数值复核、h≤3/Q16/cost≤1 子域、h0 None、完整反事实树、失败围栏与无自动重试。它仍不证明真实观察来源、有限头当前 owner 状态、费用结算、物理 deadline 或一般生产 adoption。新 source 的真正 native 资格仍须用该冻结协议取得独立实际原件。
