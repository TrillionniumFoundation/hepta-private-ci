# 固定终端 harmonic：真实生成器资格结果

状态：**ai395 的五个独立逻辑任务全部通过，完整原始文件树已核验。**
这关闭的是固定动作、固定正终值的完整生成图梯度资格；本阶段没有
optimizer update，没有打开正式 TRAIN/TEST，也没有评估动态策略收益。

## 执行身份与证据

执行的是此前封存的同一源码包，而不是看到结果后改写的协议：

| 身份 | SHA-256 |
| --- | --- |
| source manifest | `1f2a71911799caac2197bcef7603f6b195fd8103bed823c0952352b68de36579` |
| protocol 原始文件 | `1d9c0779c0eb4e9abe98acb53355e4e47df97fc3e5146402460736055f7ae386` |
| ai395 数值环境 | `1dcb833f115382452fa9c9734ce914929486cd5021777a8b95ef23a34c11fd1a` |
| 五任务 collector 原件 | `fbe10c53e6ff90b58beff92ee93cb93a595283be3f2b40f1d710e4ae6f3b6a31` |
| 完整远端文件核验原件 | `414b80c7d6f8b0dff4a4b43227e874e2d48052a4c591b56095c5172a37581908` |
| 全部科学 JSON 原件压缩包 | `d35821b6d56f035557c56aa9568d319e31f1896ecbf4ea4ba6234a06a5870aed` |

源码已在 [b5f15e2e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5f15e2ef3cc69ecd74337216ecae568c2e5d0b1/experiments/multimodal_output_portfolio/harmonic_root_qualification_20261208)
发布。环境为 Python 3.14.4、Torch 2.13.0+rocm10.0.0 的 **CPU** 执行、
NumPy 2.5.2、Pillow 12.3.0、模型 FP64、1+1 线程。软件 build 字段由
原始 `ENVIRONMENT.json` 和每任务 `TASK.json` 绑定；没有使用 GPU。

五个任务分别有独立 execution key、原 h job、终态 exit code 0、完整
stdout/stderr 和任务哈希，见 [EXECUTION_LEDGER.json](evidence/ai395/EXECUTION_LEDGER.json)。
原 Colab 的独立组件任务仍是 UNKNOWN；没有把它假定为零效果，也没有
用它的部件拼成 ai395 资格。

## 完整科学人口

| 计量 | 实际完成 |
| --- | ---: |
| D 主样本 | 32 |
| 独立归一化样本 | 96 |
| 只改变目标的重放样本 | 8 |
| 实际生成粒子总数 | 136 |
| 实际原生 core transitions | 272 |
| 实际四模态文件 | 544 |
| optimizer updates | 0 |
| 正式 TRAIN/TEST | 未调用 |

四个祖先各执行两个资格条件：一步 shared 和三步 shared；每个条件
D=4、NORMALIZER=12，另外一条目标重放。文本 Rao–Blackwell 分组只用于
精确条件期望计算，没有被重复计成实际生成样本。组件资格本身不生成媒体。

## 数学组件：完整文字 law 与真实量化 cell

终值是同一个固定的 `G=1+k(Y,target)`，其中联合 characteristic kernel
取值在 `[0,1]`，因此 `X=1/G` 在 `[1/2,1]`。文字项计算的是条件下的
`E[1/G]`，不是先平均 kernel 再取倒数。

八个文字案例均对完整 63×17 law 及每例全部 80 个原 logits 导数作
独立枚举对照；常规案例最大梯度绝对差为 `4.575333167888829e-17`。
专门的稀有非目标类案例在目标概率已经舍入为 1 时仍保留
`6.382882228263555e-23` 的非目标导数，以 atol=0、rtol=1e-9 检验。
这没有证明 dominant logit 的相消在 binary64 中无误差。

两项负向对照确实被区分：只保留 16 类而丢弃剩余质量的数值差为
`0.8734346447560615`；对 kernel 均值取倒数的差为
`0.0005673010934851286`。

图像 canonical score 对全部 256 个量化 cell 解析积分；两个 mean
案例的梯度分别为 `5.9714383687500755e-5` 和
`-3.6332546709921825e-4`。GH32/GH64 只验证平滑 CV 的零均值修正，
最大绝对残差 `7.109157210385684e-16`，预定容差 `3e-10`。
直接对不连续量化 score 做 Gauss–Hermite 积分没有被当作真值。

## 四祖先：实际全图、事件覆盖与独立归一化

下表中的 D 范数是完整保留梯度数组的 L2；A12 是对应独立 12 粒子
Neumann 系数。它们是实现可执行性观测，不是模型排名或训练效果。

| 祖先 | hit / survivor | D L2：一步 / 三步 | A12：一步 / 三步 | inner wall / CPU 秒 |
| --- | --- | --- | --- | --- |
| hepta-17-32 | 538 / 1638 | 4.84610 / 12.44115 | 1.54682 / 2.12121 | 3.108 / 2.544 |
| ordinary-17-32 | 629 / 1547 | 3.64500 / 5.75273 | 1.56529 / 2.11544 | 2.937 / 2.472 |
| hepta-29-32 | 400 / 1776 | 4.60017 / 11.55095 | 1.49508 / 2.34791 | 3.071 / 2.601 |
| ordinary-29-32 | 460 / 1716 | 4.34297 / 10.26176 | 1.54504 / 2.34399 | 3.156 / 2.529 |

每祖先有 2,176 个 active coordinates，20 个 training-representation
layer records 和 48 个 inference-representation records。本人口的
rare-log-complement 坐标数为 0，因此本结果不声称覆盖了那个稀有 core
数值尾；它由独立 temporal 修复资格中的原失败样例检验。

所有已执行样本保留了完整模型、encoder、sampled core、四 decoder
的微分路径，global Torch RNG 未改变，模型和已有 `.grad` 状态未改变。
一步案例的两个 adaptation 参数梯度为 `None`，原样保留；三步案例没有
`None`。55 个参数数组中，一步有 47 个、三步有 54 个非零数组。
无输入模态或未被当前图使用的坐标可以合法为零，没有强行填零或制造非零。

八条目标重放均实际改变了离线评分 X，同时 core 原始轨迹、raw emission、
媒体和 RNG 完全相同。每祖先五项 packet 负向准入全部拒绝：错误角色、
不同完整条件、修改返回 X、修改返回 D、未封存/修改原始 receipt；共 20 项。

## 完整性与可复核位置

[QUALIFIED.json](evidence/ai395/QUALIFIED.json) 是封存 collector 的原始输出；
[VERIFIED_REMOTE_PROFILE.json](evidence/ai395/VERIFIED_REMOTE_PROFILE.json)
绑定五份完整归档、全部 1,702 个 regular files 和 511,173,876 原始字节。
全部原件仍保存在其中列明的 task-owned ai395 目录，已实际逐文件核对
精确集合、字节长度及 SHA-256。

[SCIENTIFIC_JSON_ORIGINALS.tar.gz](evidence/ai395/SCIENTIFIC_JSON_ORIGINALS.tar.gz)
包含全部 382 份科学 JSON 原件、解压后 2,175,502 字节；压缩包为
469,286 字节，原件清单见
[SCIENTIFIC_JSON_ORIGINALS.json](evidence/ai395/SCIENTIFIC_JSON_ORIGINALS.json)。
该完整 JSON 子集已经回传并再次核验，见
[LOCAL_JSON_VERIFIED.json](evidence/ai395/LOCAL_JSON_VERIFIED.json)。
这里没有声称所有大体积二进制原件也已复制到当前工作目录。

## 这次资格关闭了什么

现在有实际执行证据支持：在封存的固定终端 profile 和四个指定小模型上，
完整文字 law、canonical media、同 raw CV、mixed hit/survival 核梯度和
独立根归一化可以组成一个可追溯的一阶生成图接口。

有限 `K=12` 对应的是明确的 polynomial primitive 梯度。在理想条件
满足且 D 合法无偏时，其系数相对尾界为 `15/16384`，primitive 相对值
缺口界为 `1/16384`。这些界不证明实际浮点计算完全无偏，不证明有限
PRNG 的独立性，不证明所有 Hepta 参数域的二阶矩有限，也不把该
primitive 当作常数保持的递归 harmonic CE。

真正带正即时效用的两步递归、learned continuation/actor、optimizer
训练收益及同实际成本下的动态策略优势，须由后续各自封存的研究验证。
