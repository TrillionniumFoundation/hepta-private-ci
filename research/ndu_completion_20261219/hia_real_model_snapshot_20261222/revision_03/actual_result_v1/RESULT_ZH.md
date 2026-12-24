# HIA 真实模型隔离副本：实际提交与恢复

源码提交 `31503707ff385613ba7ad7413ebbf2e0a1658dc1` 的全部32件在同一正常分支逐件全文读回之后，写入实际publication回执并唯一派发。H `1a2a72da831-d253-19ec3` 退出0，完整持久化终态确认，stdout222B/stderr173B双EOF。完整[RESULT](RESULT.json)、[原库存](OUTPUT_MANIFEST.json)、[主审检查](ROOT_REVIEW.json)和精确请求均保留。

## 实际模型与状态

对象是既有 JointLowCost STEP6007103，完整21个参数/缓冲角色、119864B。唯一编辑 `parameter::theta.image_refiner__2__bias` 的64个binary64字（512B），候选来自已通过原五门的7103/k4；其他20个角色保持。完整parent SHA为 `116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8`，candidate SHA为 `1c0f2955f342ee66ede291cdcbb711e2eeb60dcb622b8ccb04a413ebefba8b01`。

ready(g0,e0,parent) → staged(g0,e1,parent仍active) → committed(g1,e2,candidate) → restored(g2,e3,parent) 的Host事务检查全部通过。全21角色和119864B恢复；完成key重放不增加Native，同key异请求和过期parent被拒绝且head不变，同一lease正常释放。全部13项实际检查见原RESULT。

## 正常服务调用与费用

旧180s context保持原状态。新context通过正常artifact/context/Core verify/emit/machine verify/evaluate/adopt建立实际绑定，执行2次build、4个linker命令、5次SMT查询、2个reference案例及2次Native准入案例。之后同一lease完成64次正向字调用和64次逆向字调用，Native总数130。

128字函数的内部计时合计461672ns，加2次准入为467693ns。该值只表示Native内部计时；外层完成最终RESULT/库存的实际区间为17.087172024s，包含准入、进程创建、Host事务、保存及复核。不能用内部计时代表端到端性能。

最终实际库存436件、7822083B，严格小于2048件和64MiB；原434件pre-result库存加OUTPUT_MANIFEST/RESULT的数量和字节均与最终stdout相符。原104个state文件、45个runtime文件和4453件repaired tree（131730647B）首末身份一致。

## 结果范围

本次证明的是真实模型字节上的隔离提交、正常lease调用和恢复。模型forward、Linear MAC、训练、F64 continuation求值均为0；完整模型HIA forward、四模态端到端能力、科学质量采纳、生产部署和硬件/整批CAS仍有各自出口。

173B stderr为Python对finally内return的SyntaxWarning，原文保留；没有将stderr非空改为零。r2只做过AST且存在最后库存计数缺口，未执行事务；这段历史保留。r3实际最终计数门与终态均通过。

完整436原件的纯字节归档另行生成和发表。本目录已保留完整outer结果、manifest和12件实际关键元数据；原JSON含u64的字面量原字节保留，不经JavaScript数值重写。
