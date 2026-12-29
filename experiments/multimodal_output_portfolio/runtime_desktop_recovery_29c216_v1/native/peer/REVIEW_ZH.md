# Native six V1R2 独立审阅与保存值交叉核

结论：ADMIT_SOURCE_ONLY_V1R2；原实际仅限两行六命令的 SAVED_ACTUAL_CROSSCHECK_PASS。0 新 native/候选/H 调用。

## 源与真实 wire 域

MF d016d43ee59c198cc6d8aeaf4c91bf5c6dace85eb2751dd28fe08301e09332e8，3655 B；source ZIP dc634f7cb40ed664815084411292b26a0fadcf6a77ffb64711a0b9c0ad5362cc，89067 B。完整 23 payload/24 ZIP SHA、CRC、EOF、3 AST 核同。全文读 qualify_worker、runner、实际 Rust wire、协议、模板、域附注和全部差分；client 原字继承 R1 全读范围。

Rust FixedInteriorLaw 明确六有限 F64；p∈[1/16,15/16]；bits(q)=bits(1-p)；xm<0<xp；ym、yp∈[-.35,1]。新 Python 域门逐项对应，包括补权原字。域完整报告先 durable 保存到既有请求，才断言和发送。原 Rust covariance/profile/residual/authority 门不变。

新 B=(.75,.25,-1,3,.25,.75) 合法；旧 B=(2,1,-1,2,.25,.75) 非法。此前我方对一般正权公式的手核遗漏了实际部署 wire 更窄域；本包保留 ACTUAL_DOMAIN_LIMITATION 原文与旧 peer，不追认 R1。作者 R2 更改的是明确新 fixture，不称原数学完全不变。

## 独立手算

令 S=q+p，m=(q·ym+p·yp)/S，d=xp-xm，du=yp-ym。一维两原子 z=du/d。mean_bar=z_bar=1 时，raw-weight bars 为 ((ym-m)/S,(yp-m)/S)，increment bars 为 (du/d²,-du/d²)，utility bars 为 (q/S-1/d,p/S+1/d)，increment convention 的 duration bar=0。

A 前向 (mean_x,mean_u,C,cross,z)=(0,1/2,1,1/4,1/4)，VJP 按 weight−,weight+,increment−,increment+,utility−,utility+,duration 排列为 (-1/4,1/4,1/8,-1/8,0,1,0)。

B 前向 (0,3/8,3,3/8,1/8)，VJP 为 (-1/8,3/8,1/32,-1/32,1/2,1/2,0)。B 的 C=3/4+9/4=3、cross=-3/16+9/16=3/8，不强制 C=1。ambient 权重偏导与 wire 规范基点不冲突；若未来以 p 参数化，仍须 weight_plus-weight_minus 和真实 increment(p) 两条链。

## 增量、计数和保全

实际旧目录 7 个成员变化，其中 MINIMAL_DELTA 是自描述 metadata；作者 patch 正确覆盖其它 6 件。独立 checker 初次漏计此 metadata，exit1 原件/原脚本保留；仅修该计数与 patch 排除项后 87 checks/3 AST exit0。未跑候选。

client 同字，runner 只有 KEY→v1r2；原 single-link、binary SHA、40 秒 work/绝对60秒/最多20秒 closing、CPU30/35、AS512MiB、原证据/ZIP门不变。工作超时先武装硬 closing 再抛异常，最终 receipt/stdout 同期限；硬终止仅保证 durable prefix。

计数为 HELLO+2LIN+2VJP+QUIT=6 命令/2 context；1 protocol+15 native callback+8 两行请求/返回+24 检查+1 complete=49 records。两域报告嵌入既有请求，不增加命令。VJP 仍核 issued primal/handle/digest；失败 abort 不重发。模板新 key、runtime_binary 路径、同590392 B/9f2eaa5454f73f8e833703f341d7b01151bfbf0e801f8f9594c3562e76e9b291，authorization/source/build 初值未伪造通过。

## root 已保存实际的独立交叉核

job 1a2bc65180b-49c7-78b2。原 ZIP 74980 B / 56e00ba34fd429c0bf6f6114722fb12d535fab32f73269ad5fd4ca40fb627e76 全57成员读取、CRC/EOF及全包SHA；49 records 逐 index/label/sequence/SHA join。源前后等于已审 MF，normal request 与 canonical START.job、status、完整两流同源，exit0、complete/durable、stdout82/stderr0，receipt/archive/截止关系闭合。

149 saved-only 关系检查通过。24 保存 F64 字仅解码为 Fraction，与本报告显式手算值逐项比较，全部精确零差；未重新计算 native/梯度。15 callbacks、2 wire reports、6 commands/2 contexts 均核同。只证明固定两 law/seed 的功能相容，原结果 uniform_IEEE_or_rebuilt_binary_word_equivalence_claim=false 原样保留，不外推模型/所有输入或性能。

same_point 域附注中的七来源本次仅身份核对；完整 same_point V1R1 全链审阅另行处理。旧 unused helper/前置说明必须新身份更正，不能据此六命令通过代替 F/N2/10R 实际。
