# 递归 NDU 费用位置的实现与独立复核

已实现正确的连续变量变换与离散累计费用递归，并保留原 owner 的 terminal-cost profile。整个固定数学入口只有一次，未执行 H、模型、Reader、训练或新参数候选。

## 关键结果

原 U_T=R-C_T 的 BSDE 在 W=U+C 后，driver 为 f(t,S,W-C,Z_W-k)-c，其中 dC=c dt+k dB。有限变差费用取k=0。直接沿用f(W,Z_W)-c会改变目标。

原 Mobius profile 的离散递归需要把 child 的累计费用 C+c_e 保留为状态，并在进入原 flow 前恢复child net值。正确变换保持 W=U+C，不能只用node id缓存不同C的上下文。

固定精确反例E=9/8中，正确费用口径选择B，优势3/170；错误的flow后扣费选择A，优势1/110。一般位置差恒等式经符号多项式通分后余项严格为零，未用有限采样替代证明。

两层随机费用DAG中，C0=0的根值U=W=-1337940/750661；C0=1/4时U=-177612/86851、W=-623597/347404。每个相同(node,C)上下文都满足W=U+C，但interior W依赖已发生费用。

## 验证

原入口完成19次精确scalar flow、4次tree evaluation、28次递归调用/返回、24个唯一上下文和4次memo hit。独立checker的276条语义断言全部通过，原源码与帽未变。

Root 另外完整核读3个JS和proof，并用ROOT_REVIEW.js独立核914项（含算术守卫）、642次有理运算、15个scalar公式检查、21次多项式乘法配对；重核全部24个保存上下文和12个nodewise平移关系。没有调用原reference evaluator。

SOURCE_ENVELOPE.json无损保存原source blob 13a8569249b83716d0e41272bf9724142b1e6cad，66892B / b9cca3b8767f562e463b7cdbf4b432b935143bd5994bb06c307afa0eed4a2ce5。ACTUAL_ENVELOPE.json无损保存原12成员actual blob 0d886d12e117c8c1127c1cf5963006c982d50a96，128097B / da146c82af7fb7003a69d071a60b304f033e0daa6a7213d9aabb59fb3d54d761。全部成员已完整逐pin核对，9个原source成员保持逐字一致。

## 接续规则

本模块用于保持目标语义。它不把费用变换算成NDU改善，也不改动已接受owner的原收费位置。随机k只用于一般semimartingale变换，不表示物理计费账本含扩散。E是固定数学semigroup参数，不是已执行owner的分数时长。若C对actor隐藏，须保留原belief和观察约束，不能因为数学增广状态而免费公开信息。
