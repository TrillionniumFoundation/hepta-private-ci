# Unit9 block-local CSE 候选：源码级证明与消费绑定

本候选只在原 Core 的同一个基本块中复用整数常量和相同的 typed checked multiply。当前阶段只生成 IR、逐节点映射与独立结构核验回执，不调用官方 HIA verifier、compiler、linker 或 native image。旧 66 项资格、10 次实际调用及负性能记录仍属于原版本。

## 变换范围

const 只接受 Python 精确 int、绝对值≤2^53−1、相同输出类型和完整 attrs。超界 literal 原样保留；原 Core 中的 sign bit 大整数不会经过 JavaScript 数值重写。

int.mul.checked 要求两个有序参数经过本块别名归一后相同、两个参数及输出类型相同、attrs 相同。第一个运算保留，后一个值别名指向此前保留的输出。本候选不合并 add，不做常量乘法折叠、交换律排序或移位替换。

所有 buffer/read/write、函数调用、比较、显式分支检查和其他运算在原位置保留，只允许其标量参数使用等价别名。模块/函数/基本块头、块顺序、effects、函数签名、分支目标、循环和对外 ABI 不改变。

## 为什么复用保持 checked 语义

SSA 标量在定义后不变。同块内较早的相同 checked multiply 支配较后的该运算：若第一次因溢出失败，原程序不能到达第二次；若到达第二次，第一次已成功且参数、类型、attrs 完全相同，返回同值且不会新增溢出。因此复用保留首次溢出检查和相同失败位置。被复用节点自身对应的重复检查随该节点省去，其余显式 guard 节点没有删除。

中间 buffer 写入不改变这些 SSA 标量；候选不复用任何 load 的结果，也不假设内存恒定。该理由不扩展到跨块复用、外部状态读写或任意后端优化。

实际变换同时更新后续 op 参数、jump 参数、branch 条件/两侧参数以及 ret values。逐节点映射覆盖原1227个运算，KEEP 与 REUSE 分开；每个 REUSE 必须指定同块更早且实际保留的见证节点。

## 独立检查范围

check_cse_candidate.py 不调用变换器来推导答案。它根据原/新 IR 与映射逐节点检查：所有保留运算精确等于原节点经已证别名替换的结果；每个删除节点满足上述两个允许规则；首见证未被删除；没有多余候选节点或证明项；块头及边一致；新 SSA 参数均在本块定义，边/return 类型匹配。

另对候选做四个定向反例：改动高位 literal、删 buffer store、改变边目标、把见证改成当前节点。反例更新候选字节声明以越过纯哈希门，要求真正结构门拒绝。此有限源级检查不是官方语言验证或后端精化证明。

## 源码身份与未来实际消费

原 IR SHA 293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f；原生成器 SHA fa404d638d1b8ce8a706c3289e678084fedbc55ed41bbe46151c5d8cc533720a。新 IR SHA、变换器/checker SHA、逐节点映射 SHA、已核55源闭包身份列在 SOURCE_MANIFEST.json 和 BUILD_BINDING.private.json。

隔离目录 candidate/unit_f64_gram9.core.json 放置新 IR；candidate/run_unit9.py 保留已审原 driver 的逐字节副本，SHA 7a02029d826b1875bc3fc78ab9db40b7183050eb678be48bcbd3fba5d7b50fff。该 driver 的 build 函数直接 read 此 Core 文件并将同一 decoded 字节交 hepta.hia_core_api.build_core，backend=native、kind=shared、唯一 export=pft_unit_f64_gram9、extent46656。build 不重新运行原生成器。

编译器保持 4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05；55源 manifest 和每个文件在本次源码冻结时核过。没有因为 Hepta main 前进而换工具链。消费绑定说明的是已存 driver 的具体读入点；此阶段没有生成可冒充已准入的执行 protocol。下一正常执行冻结需单列新 scope、candidate ID、新 Core/source pins、完整源 bookend 与四阶段终态，再由该已审调用点实际消费新字节。

## 结果解释

预计删除220 const 和22 usize checked mul；独立结构回执决定实际数目。旧编译器默认 stack-slot 模式下的预计帧为3104/4880/3376 B，必须由未来新 build 才能确认实际产物。

当前候选没有 native 性能标签。原完整路径约3.07–3.12倍较慢；原四轮成本反事实表明只靠 FFI 改进要追平 Python 均值需约19–23倍窗口加速，所以这次最小改动不能先验视为性能闭合。
