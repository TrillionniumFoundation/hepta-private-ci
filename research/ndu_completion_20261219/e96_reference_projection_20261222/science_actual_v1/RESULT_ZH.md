# E96 真实参考导数：27 份原输出全部发表

实际科学 H 1a2a77b5a06-d253-1a98f 已退出 0，完整/持久/终态确认与3480/0 B双 EOF 均核对。三种子各512图，共1536图；旧64行、旧成本切片、moment与320叶字值全部逐项复现。

新增实际 reverse API 为4608，原上游4608另列；新增 Dense23040、forward MAC992919552。driver wall51.937754970 s / CPU51.703641135 s；父到stdout54.767006973 s。反向MAC尚未定义，保持unknown，不用forward计数代替。

固定有理/二进制参考聚合实测1,135,929次Fraction检查、1,489,920次dyadic输入、67,875,840次dyadic操作，最大Fraction3969位、最大dyadic549位。原runtime与源首末相等，模型、RNG、hook和数组均恢复。

全部27原件共27,534,128 B已全文核对并发表。21个原始文本保持原字节；6个原始NPZ/gzip共23,987,231 B切为二进制片段，每片及完整拼接均核原SHA，未解码、再压缩或重建内容。分片发表提交为7103:28dfe728、8207:64839782、9301:95efc1e6。

reassemble_originals.py 会先核固定原MANIFEST和全部片段/完整原件，再向新的输出目录写入27份原字节；使用 Python3 加 --output 指定不存在的新目录。原始MANIFEST的SHA为604c3212c97a86a1def0eca7e4783c3fb66ce7be8cca31fd559d944a99a442ab。该工具只拼接与复制字节。

本次原科学作业没有执行新rank、LP、候选或端点评测。后继真实稀疏诊断已单独完成三组正方向及独立检查，见 [downstream_actual_v1](../downstream_actual_v1/)；其成本和结论独立记录。原保存对偶的非零新块投影本身不充当扩块收益证明。
