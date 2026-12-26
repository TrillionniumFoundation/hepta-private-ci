# HAR 官方数据准入与一次冻结预处理：实际结果

本片完成了同一份官方 UCI HAR 原 ZIP 的固定与原六源码 curator 的一次执行。产物可以作为后续七臂、八 seed 实验的共同数据输入；本片没有训练、参数采用、Reader forward、HIA native 调用或模型评估。不能据此声称任务效用提升或 RSI。

## 固定来源与实际输入身份

官方页面：https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones

页面原文中的下载 URL：https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip

官方原 ZIP 位于 download-attempt-v2/SOURCE.zip，61,005,872 B，SHA256 c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031，Git blob a8a03266ba177e01e565b6327d8963099a55a720。这是此次唯一成功下载后观察并固定的身份，不是假称事先已知。所有后续方法必须使用此身份；没有基于效用选择另一个下载或样本。

外层目录为预声明 nested 模式，包含 UCI HAR Dataset.names 与 UCI HAR Dataset.zip；内层 ZIP 60,999,314 B，curator 记录其 SHA256 为 2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0。

## 保留的失败与修订

原 V1 GET job 1a2a52fc2d3-d253-16874 仍为 authoritative exit 1，在媒体类型准入失败，0 B partial；源级调用顺序表明未进入 response.read。其完整 GET 响应头未被保存，不能补写或推定。

父代理单独批准的 HEAD job 1a2a534ae14-d253-168e8 返回200，实际无 Content-Type/Length；未读 body。HEAD 不恢复先前 GET 的头。

V2 在任何响应准入前先保存所有原头，并仅有条件接受确实不存在的 Content-Type；未知、空或重复声明仍拒绝。它继续要求官方URL/200/identity、80 MiB界、PK0304首块和完整目录/预声明容器。V2 GET job 1a2a53a332c-d253-1695f 实际 exit0；新 GET 的原头确实也是无媒体类型、chunked。没有第三次 GET、没有重试或镜像变更。失败与HEAD完整69成员原包留于 failure-preservation-v1/。

## 实际冻结数据产物

原六源码清单 SHA256 818e71113ea0dc4b4a500e7534e6301d198e050e98c7c450031a0ca9fa2b6a88、设计冻结 V2 SHA256 54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd 不变。curator 真实 job 1a2a53c6ead-d253-1698c authoritative exit0，内层原 prepare_har.py exit0，stderr为空。没有按观察结果修改主体划分、窗口规则、下限、类别、预处理或候选。

| 分片 | 实际窗口数 |
|---|---:|
| T1 | 256 |
| T2 | 256 |
| G2 | 256 |
| V1 | 135 |
| V2 | 151 |
| E | 445 |

独立窗口总数为1243；G2重用已选窗口，角色计数相加不能当成独立样本数。所有prepared文件共4,315,696 B，原件在 curator-attempt-v2/prepared/。

所有七臂、八seed共用一份仅由T1拟合的归一化参数：public/NORMALIZER.json 7375 B，SHA256 643924769365ce67ffa4a427366df67d692e5ced07a93665dbb53748d9508a54。原执行门核对256 fit IDs、每channel32768点、Q24和16×12布局以及同一archive。没有使用V或E拟合归一化参数。

PUBLIC_MANIFEST.json 2042 B / SHA256 3c23782488b6c2af38ab92596d097d531c56a03603d0106a2a4769d185ce540a，公开输入只指向train/与validation/；V标签位于evaluator/，E原件位于sealed/。E已由curator物理读取、处理和封存；E_open=false指尚无learner/evaluator的E访问或模型评估，而非谎称无人读取过E。这是执行访问规则，不是以目录名称实现的OS安全隔离。

## 实际成本与范围

V2下载 wrapper wall 39.474622013 s、CPU 0.382875079 s、进程峰RSS 29,749,248 B，932次body-read API（含EOF），收到和保存均61,005,872 B。

curator wrapper wall 12.150225158 s、自CPU 0.070482153 s、child CPU 12.022918 s；最大单体child峰RSS 232,026,112 B，wrapper峰RSS 26,202,112 B。二者不是同时总峰。wrapper计时不含最初身份预检，完整supervisor原请求/终态另存；没有用资格本身作任务学习的运行成本。

下载与curator分别有独立ROOT GO、唯一key、原stdout/stderr和权威终态。0 model / 0 Reader / 0 native / 0 training。后续实际科学实验仍需冻结完整harness与独立GO。

## 交付与保留边界

此次 metadata evidence 包只包含源码/原GO/原请求/原始控制日志、已保存头、目录清单、结果/数据身份和公开normalizer元数据，以及原失败包。它不包含61 MB原ZIP，也不包含T/V/E数值或标签payload。全部原始数据与prepared产物继续在以上ROG目录保留，身份来自本次原curator回执；此元数据收档不会读取sealed/E payload、重新处理数据或运行模型。

CURATOR_V2_DELIVERY.json给出完整文件清单、大小和原SHA；它不等于声称所有payload都已进Git。Git发布仍由父代理统一执行。
