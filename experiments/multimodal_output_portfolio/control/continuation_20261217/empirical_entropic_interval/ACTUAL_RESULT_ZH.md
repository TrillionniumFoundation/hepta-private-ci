# 严格经验 CE 包络：首次实际检查原件

源阶段：149c6ad67ad004c8cbc7043f484c0e4e579d45ff。该阶段保留作者与独审在执行前的原始状态文字；本件记录随后唯一一次 ROOT 实际执行，不覆写旧状态。

## 实际结果

2026-12-18 10:30:20.043737–10:30:20.262287 UTC，父监督 run_interval_once.py 启动冻结检查器，子进程 exit 0；8 次成功调用、其中4个独立 Decimal200 有向参照、26个指定拒绝全部通过。每个参照的整个有理区间均包含在核心返回区间内。所有实际输入的规范原字节 SHA256 又从报告独立核对一致；后续收件没有调用核心或重跑病例。

实测子 CPU 0.190504 秒、父监督观测 wall 0.21625655999923765 秒、峰值 RSS 13,893,632 bytes。实际环境是 x86_64、Python 3.12.16。已设置 CPU affinity 单核0、CPU soft/hard 5/6秒、地址空间128 MiB、单文件256 KiB、wall10秒；子进程退出后原 process group 观测为不存在。源前后 SHA256 一致，timeout=false、error=null。详见 actual_run_01/ACTUAL_INVOCATION.json；这些结果仅对应固定病例，不是1024-atom全域压力测量。

verification.json 原件31,119 bytes，SHA256 34955e7eeae1a82fe399e5dfd7ecd9922935f93459793411021ae72f3d57d1ce。stdout原件47 bytes；stderr原件为空。REQUEST、原调用报告、完整验证JSON、两份原日志及父监督源码均保留。

## 数值结果与含义

- 常数例的 CE 严格等于1，手工提交point1的误差严格等于0。
- count=1/2、payoff=0/1、η=1的 CE 约0.5471675747360586；区间宽度约7.10519×10^-56。原概率始终是整数count/N。
- 给该例整体精确加1/8后，两个CE端点恰加1/8，partition区间原样相同。
- η为0.7原F64位字的负center案例约0.7324994106313678，未将位字替换成7/10。
- η=16、N=16384、η跨度32的边界案例，以及η=2^-10、跨度32的案例均通过。后者区间宽度约6.32955×10^-53；所有成功结果满足精确宽度≤2^-100。
- subnormal案例只严格包在[0,2^-1074]内，没有相对高精度声称；拆count和负零仍保留相同数学区间。
- 26个冻结非法输入均触发指定Rejected类型和规定原因；完整名称和原输入hash见验证JSON。

以上小数及宽度的科学计数写法只是展示近似，验收使用原JSON的精确整数分子/分母。point0/point1是固定检查输入，未声称由Rust产生。

## 已关闭与仍待接线

已闭合：受限精确输入 profile 的区间数学、源码独审、唯一首次实际检查及原件归档。
未闭合：实际 immutable model/owner/target 与真正 Rust point 的共同来源绑定；Rust tilted_weights/weight_sum 的数值误差；总体采样、动态 critic 与真实自然任务收益。

本次 new_samples=0、model_calls=0、rust_calls=0、old_gate_reruns=0。production_adopted、candidate_accepted、population_guarantee_established仍为false；现有生产 Rust numerical_error_bound=None未回填。后续可将绑定同一实际输入和point的有理误差上界向上转换，但必须另有真实执行原件。
