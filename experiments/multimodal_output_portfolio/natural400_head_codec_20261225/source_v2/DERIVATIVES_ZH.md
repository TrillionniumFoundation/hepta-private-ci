# 四模态 head/media：固定25资格范围

本独立profile保留根代理五模块原字；源码准备不包含资格成功结果。

## 导数

\(d=(16448,3072,16000,12288)\)，16输入、N=2，总参数
\(\sum_m17d_m=812736\)。\(r_m=XW_m^\top+b_m\)；文本为64×257 reshape，其他三头为tanh。
给定固定四输出余切，令 \(B_0=\mathrm{reshape}(C_0)\)、\(B_m=C_m\odot\tanh'(r_m)\)，则
\[
\bar W_m=B_m^\top X,\quad \bar b_m=\sum_nB_{nm},\quad\bar X=\sum_mB_mW_m.
\]
八W/b块方向加一X方向，用同一四输出内积之和。h=2^-13，门为
\(10^{-8}+2\cdot10^{-5}\max(|FD|,|AD|)\)。1基准+18扰动为19完整forward，1reverse；17正常owner。72目标reduction、9解析reduction是实际所观察函数调用，不是FLOP或全坐标证明。

## Codec

复用基准head row0，只有1次compose，不另加head forward。一个synthetic输入packet包含：多字节UTF8可见词/underscore；32×32RGB中央16×16填128；16000 PCM词中央8000填0；4帧AVI中间2帧填128。PCM可见索引0/1明确为−32768/32767。没有完整隐藏target。

四输入分别真实serialize/decode/admit；compose输出四真实UTF8/PNG/WAV/AVI。各自实际decoder的全部可见词及按基准head决定的缺失词都保存后比较。PCM走整数序列化，保留−32768。argmax/round/codec没有导数声明；head VJP不能代替真实媒体奖励梯度。quality/exact_reward不调用。

12拒绝：features F32/shape/nonfinite/range；box；不同合法owner消费旧tape；改变tape；head targetkw；packettype；changedmemory；compose F32文本headrow；compose targetkw。正常19/1之外，5失败forward、2失败reverse、1失败owner、1失败admit、3失败compose单列，另1合法不同owner。target=None只测试签名。seal是内容身份，不是秘密认证或同字节实例唯一性。

## 完整保全与边界

每个独特数组原字只存一次NPZ uint8 words；每次请求/返回完整结构含原dtype/shape/strides/flags和原字SHA。引用复用须完整读回字节相等。fixtures/directions同样保全全部NPZ；真实媒体原bytes单独保存并有扩展名索引。没有丢失数组或科学调用。新raw/science ZIP96MiB、outer192MiB，不修改旧28 profile；超cap保留失败prefix，不删原件。

没有旧bank/foundation encoder/监督目标奖励/参数更新/QVI/Rust/HIA。X是固定synthetic16特征，本批不声称自然质量、全链训练或codec可微。所有时长包含原件保全，不是latency实验。根审查发布前0数值/codec执行。
