# 完整 HIA 六 limb Gram：真实 native 资格结果

## 已完成的门

固定 ROG 协议按 prepare→build→qualify→actual 完成四个正常 HeptaRuntime 进程，均有 exit0、持久完整输出和明确终态。内部控制器分别确认同身份进程组清理与唯一 reap。48 个合成案例全部通过；随后两份既有 lifted 数据各执行28行与补零到32行，共4次，每次561项全部精确一致。没有重跑旧144项组件资格。

| 身份 | 结果 |
|---|---|
| 本次协议 SHA-256 | 39dd7e2a4fa600b0c35ebf89369bedba5b235d29bc611795b2dc16653b69caf0 |
| 完整 Core | 70,224 B；586c302a215169e6d7b895be4a557361c5fbcd83a25686a170287f58cd926fd0 |
| 原 lifted payload | 111,267 B；7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b |
| 固定编译器 | Hepta@4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05；55文件，748,849 B |
| 新 native 产物 | 38,376 B；9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61 |
| 唯一 export / import | pft_gram6 / abort |
| 执行环境 | 正常 HeptaRuntime 配置宿主 ROG，Python3.14.4，direct native x86-64 |

原本地Python3.12 draft的五份不可变Git blobs保留。新的ROG profile独立固定Python、linker、libc和root；旧宿主组件成功不代表新宿主行为已验证。新版本执行前经过语法检查、原11个生命周期函数逐文本一致检查，以及Core/payload/55源身份核对。hosted-python是编译器生产者身份；数值计算运行于新native ELF，没有宣称编译器self-hosting。

临时环境重建丢失了Core副本。恢复时只调用原SHA固定的IR作者和辅助类，重新序列化源码，得到完全相同的70,224 B/SHA；新回执明确是IR字节再生，不冒充archive提取。这一准备CPU0.039928521秒、wall0.042821964秒，0 HIA verifier/Gram算术/native。实际payload从持久原件复制，未重构。

## 48例的实际覆盖

20个有效案例覆盖32×33最大域、零权/零source、负cross、大数完全相消、跨六limb borrow和符号翻转、单行/单列、6个固定seed形状及输入/输出各一次unaligned。28个外部拒绝案例覆盖维度、N/Z界、输入/输出精确长度、extent/null/exact-alias及末尾非法元素。全部比较精确ABI高32位与Core低32位，不能用泛“非零”替代指定拒绝码。

每次有两块真实存活、互不重叠的guarded allocation。整个input allocation不变；有效调用中output workspace之外所有字节不变，包含unaligned slack；外部拒绝中两个完整allocation均不变。前3927words逐项核符号、limbs<2^31、sign0当且仅当六limbs全零、当前k紧密上三角和unused槽零。后283个scratch words未混入Gram输出，也未要求全零。

normalize_exports、emit_wrapper及两个reference函数在实际编译中各观察2次。调用点与前后owner均为未选择的hosted reference，函数code/source身份一致。来源核对、实际owner观察、固定ELF export/import、持有文件描述符加载及调用后字节复核均通过。

address-wrap与非exact的partial-overlap未在本48例集合测试。原144项不能替代这些未覆盖项；本结果不是整个编译后端的refinement证明。

## 两份原数据：每次全部561项

actual未重新计算Python真实Gram oracle，只解析原payload输入、指数、source pins和已有561项upper_triangle，编码成规范输出对照。每父只有一份原28行记录；32行版本加4个全零权/全零source行，不是新独立样本。

| 父本 | 行数 | 精确相等项 | ABI/Core | 单次native wall |
|---|---:|---:|---:|---:|
| configured_parent | 28 | 561/561 | 0/0 | 4,149,781 ns |
| configured_parent | 32 | 561/561 | 0/0 | 4,537,995 ns |
| latest_retained | 28 | 561/561 | 0/0 | 4,132,760 ns |
| latest_retained | 32 | 561/561 | 0/0 | 4,621,131 ns |

configured两次规范前缀SHA均为6debb5e150cd120597d634bbc88eb858d1f271b714f56c7f6c70085d442e34ea；latest两次均为af0b4ab4f29f46bfba0f17c74daf74aaceadebd374f88870ec29ea9aab090490。只比较前31,416 B规范区，padding不变性也不混入scratch。

四实际调用静态digit multiplies合计554,400、row-end carries277,200；28/32行每次分别129,360/147,840与64,680/73,920。这是源loop次数，不是硬件指令计数。四实际调用wall合计17,441,667 ns，48合成调用wall合计21,939,806 ns。各例一次，没有重复benchmark、预热、置信区间或同链路baseline，不能据此声称训练或通信加速。

## 成本和资源边界

| 阶段 | worker SELF CPU秒 | observer递归后代CPU秒 | observer wall秒 | worker峰值RSS |
|---|---:|---:|---:|---:|
| prepare | 0.175420 | 0.323241 | 0.392873309 | 48,070,656 B |
| build | 0.427246 | 0.642603 | 0.695933810 | 53,858,304 B |
| qualify | 0.175430 | 0.368171 | 0.754373912 | 50,098,176 B |
| actual | 0.174795 | 0.353053 | 0.377250710 | 49,610,752 B |

递归后代CPU合计1.687068秒，四个observer wall相加2.220431741秒；observer自身CPU0.002526397秒另列。外部H服务/传输、agent间等待、旧144测试、source/IR准备、归档都不在该总数内，不能当提出任务到交付的总时间。

四阶段保持原CPU soft/hard、AS、FSIZE、NOFILE、1CPU affinity和nice门，没有为成功提高预算。RLIMIT_CPU是每进程门，不能冒充全后代总CPU配额；每阶段owner-group超时和OS清理另行核验。正常H进程回执是真实准入证据；这不是Colab/Kaggle运行。

各阶段后独立create-only archive逐member回读核SHA，再从ROG按版本固定的32KiB块取回V8，完整字节/SHA本地核对并存Library：prepare90,588 B，build19,391 B，qualify75,867 B，actual69,910 B。源码与原输入独立包312,874 B也已双份保留。私有payload、workspace和完整H账号/进程回执不进公开白名单。

## 对原研究目标的作用

这次闭合了从“primitive有限资格”到“完整有符号六limb Gram编译、ABI、真实数据native调用”的缺口。HIA在该固定配置表达并执行了这段有界精确整数计算；对m≤32、k≤33、N<2^52、|Z|<2^62声明域，有限测试及两条已有记录提供可复核native证据。

Typed/source/context/exponent完整准入仍由独立来源链承担。不能将本组件成功当成全224维840块组成、物理prior来源、物理分布式通信或大模型权重训练已完成。两条记录来自已有模型特征，不是新未暴露评价数据。0新模型加载、0encoder/模型forward、0训练、0物理分布式worker。

本次52调用与q224恢复、旧UNKNOWN及124bit三Gram扩展分开。更宽整数桥需要独立源、资源界、组合规则、输出格式与资格。后续性能对照应使用同宿主Python原生大整数direct Gram强baseline，并纳入编码/解码等路径成本、单列编译；本次没有以慢解释器作为唯一baseline。

## 独立产物复核

独立peer对actual archive全部16个原始成员逐SHA核验，将原561项直接编码，与四份workspace的规范前缀全相等；还核对28/32一致、result与terminal身份，并重建预期allocation的hash与记录一致。原完整allocation字节未另存，因此这里是hash一致性复核，不冒充第二次直接观察内存。没有新增Gram乘积、native或模型计算。

peer初版在hash后按路径二读tar存在身份绑定缺口；保留其原源码/回执，V2最小修复为只解析io.BytesIO(raw)，对同archive再做一次纯字节检查，仍全相等，CPU0.023531412秒。两版本及更正说明均保留，V2是严格字节绑定复核。
