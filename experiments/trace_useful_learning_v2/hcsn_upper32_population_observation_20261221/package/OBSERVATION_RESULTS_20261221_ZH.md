# Round 0 原生人口观测：真实执行与同源一致性结果

唯一新观测 `upper32-native-population-round0-d01ae8c518bc-v1` 已实际 exit 0，结果为 `observed_and_parity_passed`。新增的完整人口、边界、速度及质量记录，覆盖原 round 0 全部 8 候选与固定 32 样本。304 项一致性检查通过；旧记录中已有的关键数值逐位相同。此执行取得了后续误差传播分析所需的观测，不产生新的训练候选或新的确认集。

## 固定范围与来源

输入来自原 reflected HCSN upper32 比较的已安装参数、forced-drive/collocation 记录和 PenDigits 数据。候选固定为原顺序 0–7，不按本次结果筛选；32 样本位置为 `(37*j+17)%1000`。复用原 Rust 1.95.0 编译器和原 law/network 源码；编译的是新增观测包装器。执行发生在共享本地 Linux x86_64 环境，单 CPU。原 Colab 比较与原科学结果保持原字节。

运行前 `FREEZE.json` 的 SHA256 为 `fdcccfb8fecbb7438dbdd5af5fa123ac7e4d845343a89138198bc9b11e82cf97`，固定 54 个源/输入文件和 3 个外部 pin。原始 RAW zip SHA 为 `68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f`；协议、源码、输入清单和执行后的再次检查均保留。运行前准备包只含源/输入，不代表运行结果。

## 实际调用与保存内容

| 项目 | 实际数量 |
| --- | ---: |
| baseline forward | 32 |
| candidate forward | 256 |
| 返回的 body trace step | 23,040 |
| forced example | 32 |
| forced law step | 2,560 |
| forced upper phase 调用 | 10,240 |
| collocation rows | 10,240 |
| lower 原生逐位比较 | 5,870,592 |
| lower 不一致 / 覆盖输入文件 | 0 / 0 |
| wrapper 显式 initial-state 调用 | 9 |
| 训练 / target solve / 回归 / VJP / JVP / CE / 云请求 | 均为 0 |

9 次是包装器显式初态调用计数；原 `Network::forward` 自身的初态构造属于其内部工作，不混同成只执行了 9 个模型轨迹。原生过程无失败、无科学重试。

完整数组包括 common lower、baseline upper、reference upper 与 8 个 candidate upper，共 11 组 state/step 流。每个 state 流形状为 `[32,81,4,56]`，保存边界 b、40 个 active 人口、8 个 age 人口、escape、active/age/age0 质量、原生总质量、质量偏差和最小人口。每个 step 流形状为 `[32,80,4,6]`，保存 drive、v、Call、Risk、events 和返回 upper 值。旧态 t、下一边界 t+1 与本步 v 的位置有明确区分。

这些人口记录原来未保存，因此只能验证新增轨迹的同源入口与原有 features/design/drive 的一致性，不能声称与不存在的旧人口文件逐位比较过。common lower 的共享是实际逐位核对后的存储表示；没有用参考 lower 覆盖候选运算。

## 一致性检查

`OBSERVATION_PARITY.json` 有 304 个通过检查、0 个失败。下列旧有数值的最大绝对差均为 0，逐位检查也相同：9 个模型的 2,304 个 features 和 2,880 个 logits；256 个 reference features；81,920 个 forced-design 分量；10,240 个 saved forced-drive；2,048 个原 saved feature-error 分量。

原 forced 顺序保持 desired → v → q → drive → law，没有以另一次 sigmoid/logit 往返替代原序列。后续可以使用实际保存的 p、b、v、active 与旧 age0 质量分析 forcing，但此一致性结果不自动给出全部浮点路径的严格区间误差证明。

## 成本与真实二进制

| 阶段 | wall 秒 | 子进程 CPU 秒 | exit |
| --- | ---: | ---: | ---: |
| 编译器身份 | 0.219185 | 0.123547 | 0 |
| 编译观测包装器 | 4.041276 | 3.764660 | 0 |
| 原生观测 | 0.985787 | 0.870458 | 0 |
| 独立 parity 审核 | 0.573878 | 0.534386 | 0 |

外层总 wall 为 6.147374 秒，包含准备与阶段衔接。原生内部 wall 为 0.951323 秒。CPU 为实际 reaped children 的 `RUSAGE_CHILDREN` 差值，各阶段的原始精度数值和 PID 均在 `RESULT.json` 中；这里不把工具轮询耗时当计算成本。

实际生成的 `native-observer` 为 4,505,128 B，SHA256 `c808c6dc231a10c957119a99f0ff6a3893a864c375ae27c0a759320238b8f81c`。编译、原生和审核阶段均记录进程限额、stdout/stderr、Linux `/proc` 观察和真实退出。预算是各进程继承的限制，不冒称 cgroup 总限制。

## 结果身份与使用边界

- `execution-v1/RESULT.json`：6,659 B，SHA `c0efa37cdd13706fcf52aea9a620fdfc32571a5d7d96e56c830f93ad3c375c09`。
- `execution-v1/OBSERVATION_PARITY.json`：62,134 B，SHA `c06bafd31d9c8cbb58ecd2a173f9cc961dcc02c412184ec8bbcb18f453c189a4`。
- `execution-v1/OUTPUT_MANIFEST.json`：7,962 B，SHA `79eee51cee775782ec15f1f4f168ca185385f44c5127c5d6346214f6c2767884`。
- `execution-v1/native/NATIVE_RESULT.json`：1,013 B，SHA `8f3150c0c8d32672df10cb9a328b7c860726d72141abdc76d74bbb2eb96773f0`。

输出清单固定 48 个成员、62,058,350 B，包含真实编译产物、日志和数组；清单本身与外层 RESULT 不在它自己的成员内，所以执行目录共有 50 个文件。原生 state/step/collocation 数组共 57,237,504 B。

本次结果解决“缺实际参考/候选人口记录而无法检验人口权重与有序符号传播”的观测缺口。它不证明 task reward 提升、全网 feedback 收缩、普遍 BP 优势或新的 foundation model 已成立。后续只读分析及其任何环境失败/恢复都另立 attempt，与本次已经完成的原生观测分开记账。
