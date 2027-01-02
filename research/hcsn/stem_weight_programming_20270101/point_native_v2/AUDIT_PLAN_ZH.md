# HIA point 复用审计与方案

状态：只读审计；新构建/原生调用/应用运行全部为 0。本文件不是源码冻结或资格结果。
固定源 private-ci@0f92c574833fd13cee9a2ee44b55088b3ee13c4f；compiler dc7c2d68440cc030426054e19665b6f20a85290a；恢复增量 cdb0e8459a12a6906887cf51da146c82a75a6f93。

## 推荐

直接复用 hia/binary64_affine.hepta；不另写浮点核。每行使用原 2×5 F32 精确扩展的五个 F64 权重，补两个零；特征 [x0,x1,y0,y1,1,0,0]，bias +0。两个 HIA 调用返回两轴连续值，原 floor 不变。全部 40 字节保留并绑定；权重作为真实数据输入通用核，不声称新特化机器码。
Q24 multimodal_affine 输入只 [-8,8] 且最终向零截断，不匹配；leased_stem 的 compiler 是 809f352…，不匹配；固定 dc7 中不存在新主线 hia_binary64_gemm.py。
树扫描 tools 5740、hia 4303、compiler hepta 245 项均无截断；23 份关键原件身份见 SOURCE_IDENTITIES.json。这不是全 research 源码审阅。

## 等价证明

沿用 Model 全域：40 字节 2×5 F32，每轴两个严格正且小于 1 的互补系数，其余为数值零；F64 求和判等 1；四元 tuple 的 bounds 为严格 int（无 bool），[-16384,16384] 内且正宽高。
令 N=2^24。至少一个系数 b≥1/2，否则两数之和至多 1−2^-24。b∈[1/2,1) 必为 N 网格点，其补数 c≥2^-24 也为网格点。任一不同于 c 的 F32 最近距离至少 2^-48，而 F64 在 1 的舍入窗仅下侧 2^-54、上侧 2^-53。因此舍入后判等必然要求真实互补；不是仅假定 authored 模型。
每轴 p=((N−k)u+kv)/N，1≤k≤N−1。乘积分子及和绝对值≤2^38，均精确落 F64；原五项与七项 fold 没有舍入差异。精确零由相反非零项抵消为 +0；合法零系数的符号不改变最终值。
p−u=k(v−u)/N>0，v−p=(N−k)(v−u)/N>0，最小距端点 2^-24。因此连续值、严格内点、floor 均保持。负数 oracle 必用 numerator // N，不能 trunc。该结论不扩到一般矩阵/大坐标/非整数 bounds。数学已获另一代理只读复核，未替代原生验证。

## ABI

Core f0(readbuf,mutbuf,mutbuf)->u32；dc7 direct backend 使用 foreign_buffer_exports=(("f0",1048576),)。C ABI 六参是三个 pointer/u64 length 对，返回 u64；高32位 ABI 状态、低32位 Core 结果。
每轴128字节：opcode2@0，+0 bias@8，七权重@16，七特征@72。输出8字节、workspace2176字节，三范围独立。只接受高位0、低位8；其他拒绝不返回半点、不 fallback。输出 <d 解包，Python 不做乘加。
通用原核域比 point API 宽：Model/bounds 校验留在适配器，不能声称通用 f0 原生鉴别模型或几何范围。每成功点两次实际 FFI；每调用私有 buffers。
拟 NativePointHead(build_directory,model).point(model,bounds)。完整模型身份及40字节每次核对；父子可共享.so但 binding分别记录 Model/program ID。首轮不改 Model.point 或 Session，先与原入口直接逐位对照。

## 构建和冷加载

首选 GitHub-hosted Linux x86_64 真实 checkout。复用已有 hia-native.yml 两仓 checkout 和 action pin；固定源码commit及compiler dc7，persist-credentials:false。跨私有仓 token 可用性以实际checkout为准。
保留真实 HEAD、tracked-clean、导入目录校验；干净进程不携其他 HEPTA_HIA_*_MANIFEST 选择。assemble_program + build_program_machine 直接编译原35002字节HIA，SHA c0f554877f0d6acb229963bf36430932620aa115714245c3ecdecc137c8e5460。该路径是Python编译器发射机器码，不称B3自举。
新增Q61导出确属dc7：257文件4764009字节，245个hepta Python blob与固定模块树逐项相同；明确partial_source_export、git_checkout_claim:false。恢复记录路径 /tmp/hepta-cell-rsi-d053-logtau-r1/compiler_source 只是记录，未检查当前存活。可复用清单，不能伪造HEAD或移除现有checkout门。其Q61资格不转移给point。
kernel receipt绑定compiler/source/Core/loaded-source/implementation/linker/target/artifact/ABI；model binding绑定canonical Model、program ID、40字节、两行权重块、adapter身份。
冷进程重新从Model导出权重块，逐字一致；按冻结期望验证身份后从私有不可替换快照dlopen。build.json不可自行重授权新hash。wrong model/point/source/compiler/so/binding/ABI拒绝。emitted_not_executed与实际qualification分开记录。

## 下一源码阶段与资格

新 hia_point.py 约220–300行；hia_point_build.py 约140–190行，合计<500。独立合同/oracle、qualification runner、短workflow分阶段各<500；不改原权重、Session、应用阈值和仿射核。
先冻结头/bounds/seed/拒绝/冷进程/时限/计数公式，再正式编译验证。包括真实.1/.3父子、1/N端点、非中心/两轴差异、负数/跨零/一像素/最大界/floor边界/signed-zero。独立oracle从F32原位模式推导整数，不调用候选生成预期；逐位比较原Model.point和floor，不增ulp容差。
ABI length/capacity/nonfinite/alias/canary单列；不使用危险无效指针。保留首轮失败，不据结果改权重。当前无应用/UI/手机运行，不声称owner已接线或开放RSI完成。

关键固定URL（完整路径/hash在SOURCE_IDENTITIES.json）：
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f92c574833fd13cee9a2ee44b55088b3ee13c4f/hia/binary64_affine.buffer_contract.json
- https://github.com/TrillionniumFoundation/Hepta/blob/dc7c2d68440cc030426054e19665b6f20a85290a/hepta/hia_native_byte_abi.py
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cdb0e8459a12a6906887cf51da146c82a75a6f93/research/cell_system_review_20261231/temporal_logtau_hia_q61_r1/reference/COMPILER_SOURCE_EXPORT.json
