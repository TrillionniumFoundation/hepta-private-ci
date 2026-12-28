# Saved-potential bridge Python接口与原HIA ABI衔接

## 三个新模块

- saved_potential_binding.admit_saved_subset(bundle_pin, metadata_pin, cost)：全字输入/原终态/固定12向量来源。返回 worlds、actions、原规范 values_exact 字符串、metadata与完整原payload pins。调用不做floor、reference、native或DP；仍须作为最终worker的一部分记录实际调用。
- saved_potential_math.compile_bounds(values, ticks, cost)：每saved rational一次，返回 (n,d)、lower/upper F64原字、两组2^-45整数坐标。容量与精确存储不满足即抛错，不能改尺度。
- saved_potential_graphs.build_fixed_graphs(admitted, protocol_sha256, run_contract_sha256, numeric_profile_sha256, cost)：固定24顺序，重用literal codec。返回全部wire/header/potential、每图来源承诺、6个尚未作大小比较的root端点。实际source行/边只消费一次供两模式，禁止丢0质量边。
- saved_potential_graphs.finalize_fixed_root_bounds(root_pairs, actual_graph_results, cost)：仅在24张实际图返回后执行；每个根绑定四张完整gate。最多6个整数比较；false不触发选择或重试。

这不是运行期公共MCP接口，不改旧参数对象或owner事务。

## 不变的机器接口

原导出 hia_bellman_rawmass_f64_potential_v1，物理签名
uint64_t(uint64_t wire_ptr, uint64_t wire_len,
         uint64_t trusted_header_ptr, uint64_t header_len,
         uint64_t out_ptr, uint64_t out_len)。
host 需 x86_64、little endian、64-bit uintptr、冻结 glibc 32 B fenv / MXCSR offset28；只在已验证本机字节与完整数值profile相同时调用。前两buffer必须独立只读且与out不重叠，out有前后canary。完整uint64返回，不能截成c_int。

输入是原HBRMF001版本1；header384、node64、edge24，mode1lower/2upper。节点 (potential,reward,action,mask,tick,edge_begin,edge_count,reserved0)，边 (mass,fee,child)，完整潜势共享于节点轴。输出HBRMO001：256B标头+n*576B行+4*536B工作区。status0与DONE并不意味着所有不等式都通过；读取refused_rows和每row passed。validation拒绝必须保留完整哨兵，实际wire与返回一起保存。

此桥不加新HIA源，不改变旧export集合，不调用内部helper。精确row核只认识有限F64原字，完全不接收一般Fraction。Python先按明确合同将既有Fraction文本变成不同的、精确可表示的dyadic候选势；这不是声称原Fraction值已由旧F64入口直接验收。

## 八承诺与可重建性

header的八digest对象全文放在各图binding。原始world/actions/values完整字节也留在输入Library包。digest_records声明不会让四个原生资格位变true。最终worker须另外完整核验ELF、三retained Python helpers、原36实际终态/资格和自己的冻结protocol/source闭包，再记录实际source_binding_passed。预设expected header不能替代整个来源检查。

每个run contract digest须由没有自身SHA循环的稳定contract对象导出；protocol全文件SHA与其分开。worker保持实际JSON数值解析前的FE_TONEAREST/FTZ/DAZ门，避免仅在调用native前才检查。

## 证据固定主体

24 wire +24 header +24 reference output +24 native output，合计16,062,944B；额外24原潜势向量103,744B。输出必须保存完整workspace，reference不省略。六根结果以grid整数和k=45保存，禁止将浮点格式化值当证据。其余事件/调用/结果元数据在新的独立总预算中预留，不承接旧36的6MiB全局限制。

