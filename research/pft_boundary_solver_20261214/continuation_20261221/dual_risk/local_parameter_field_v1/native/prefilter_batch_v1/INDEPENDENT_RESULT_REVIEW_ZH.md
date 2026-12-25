# gate33 保存结果的独立只读核对

RESULTS.json 的 SHA256 为 `9dd077e2bc4c09cf81de8db7dd51afbd3e6e678d3afe773bc66413464276eaba`；build_v2/QUALIFICATION.json 为 `3bbf6859d76cebec4b52364f90d130b2cd9f12fd2079d5cd47b1fdfcdc4c77c0`。两者绑定同一0ff2a616…源清单及新ELF `2ca097fd29d5ce43ac43919fae538ee6700ffc8610a3874091e5aa7bcce4128b`。原单对ELF与field源身份未变。

只读核对确认：资格分类计数合计974个整数oracle调用，另12个ABI检查；保存的32项功能记录均通过。真实FFI计数为单对78,985、批量2,651，started与completed一致。各组三次保存计时的中位数和两个比值已独立复算，与报告一致。没有重跑native、benchmark、模型或真实面板，原RESULT字节未变。

全门外模式的观测比值如下；大于1表示批量入口更慢。

| 行数 | 批量 / 原单对 | 批量 / NumPy F64 |
|---:|---:|---:|
| 1 | 0.757400 | 4.245999 |
| 8 | 0.667411 | 8.609700 |
| 64 | 0.659987 | 3.861967 |

批量相对单对入口降低了这次合成场景的总耗时，但仍显著慢于直接NumPy路径。首单元触发回退时，批量/单对约1.005–1.008，也没有整体收益。首次SSA拒绝仍在build_v1，不改写为成功。

这些是固定合成64列、三轮短计时和规定版本环境的组件观察；不是统计显著性、纯FFI因果分解、完整词表/模型或训练加速证明。资格回执仍明确 backend_refinement_proved=false、whole_language_soundness_proved=false；后续整数oracle通过不能改写这些编译器层面的限制。
