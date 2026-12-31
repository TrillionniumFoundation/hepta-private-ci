# 完整六 limb Gram 下一候选设计（未编译、未运行）

数学对象保持 `sum_r N_r Z_rj Z_rl`，接受 `1<=m<=32,1<=k<=33,0<=N<2^52,|Z|<2^62`。输入来自既有已验证lift；不做新模型加载或forward。真正源码和协议另冻。

## 外部格式

唯一公开入口 `pft_gram6(input:readbuf,workspace:mutbuf)->u32`，使用同一官方借用字节ABI。输入为little-endian word：`m,k,N[m],Z[m*k]`，Z为i64位型，最大8,720B。输入长度必须精确 `8*(2+m+m*k)`，workspace精确33,680B。ABI extent固定33,680，两allocation不重叠。

Core先检查输入至少16B、输出精确长度；读m/k并检查范围后才计算精确输入长度；全部N/Z验证完以后才写workspace。外部形状/数值拒绝不能改输出；内部错误允许partial输出并单列失败，不能当成功。

## 固定 workspace（word offset）

| 区域 | 起点 | words | exclusive结束 |
|---|---:|---:|---:|
| 上三角sign | 0 | 561 | 561 |
| 上三角六limb | 561 | 3366 | 3927 |
| weight两limb | 3927 | 2 | 3929 |
| 当前行abs两limb | 3929 | 66 | 3995 |
| 当前行sign | 3995 | 33 | 4028 |
| weight乘行四limb | 4028 | 132 | 4160 |
| 当前term六limb | 4160 | 6 | 4166 |
| 幅值scratch预留 | 4166 | 12 | 4178 |
| scalar预留 | 4178 | 32 | 4210 |

全部workspace先初始化零。输出为前3927 words，后面是显式scratch；k<33时未用上三角槽保持零。33,680B不是峰值RSS，native栈和运行时另测。

## 内部调用与范围

内部helper只接一个mutbuf及受控word offsets，不把同一allocation同时传为readbuf/mutbuf。它们不对外导出，前提由固定主程序建立；每条Core访问仍有边界检查。

`mul_offset(work,left,right,out,width)` 仅以width2/4调用，三个区间互不重叠；清零仅触本次out。保留已审31-bit schoolbook、carry上界、row-end zero检查。

`accumulate(work,t,term_sign)`：term0返回；acc0复制；同号相加；异号高位比较后低位带borrow相减。原地写accumulator时当前位两操作数都先读，未来位未改；term>acc时同理。完全相消写6零和sign0。

row循环m次、row-preparation循环k次，pair按j<=l枚举。索引t从0逐项递增，避开j=0无符号j-1；每行结束核t=k*(k+1)/2。最多561项/行、17,952terms，保留全部cross-pair。

weight和abs(Z) split使用mask/u64逻辑shr31。先全输入验证，再checked negation。weighted-row用2x2乘法，term用4x2。schoolbook临时量<=2^62-1；addition<2^32；subtraction在[-2^31,2^31-1]用checked i64。任一partial magnitude<2^181<2^186，最后carry应0。

## 后续资格与既有实际数据

先通过当前两组件144例真实native资格。完整核另冻source/protocol，资格包含m/k边界、最大域32x33、全零weights/sources、cross符号抵消、不合法N/Z、长度/alias/null和allocation guards。

既有 `limb_gram_reference_v1/qualification_attempt1/LIFTED_PAYLOAD.private.json` 为111,267B，SHA256 `7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b`。两parent各28x33；reference kernel SHA `ad7b65e04100f8b755357b64e29219a6b5b53b2ae9445b17853ec6bf93e866e8`；原archive SHA `047fa395ac69202254510bdddd85be29940483bd9de7db8a5042fe0621b47632`。

完整核资格通过后，各parent执行28行及4零weight/row padding后32行，分别逐值比561个sign+六limb并核两者相同。保留原source/context/exponent验证证据，不由本kernel替换。四次native调用和全部host/checker成本另计；只报告本地算术，不称Typed wire/native全栈或Colab准入。
