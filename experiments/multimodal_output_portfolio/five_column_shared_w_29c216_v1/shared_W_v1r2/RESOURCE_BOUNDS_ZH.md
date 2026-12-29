# 静态资源界与真实执行准入

本文件是源码级上界设计，未测量本包运行时间、RSS 或压缩率。所有实际结果为空。两阶段都有有限硬门；门不足时保留失败，不自动减少模态、候选、返回或来源。

## 1. 有界计算矩阵

| 阶段 | 固定成功分支工作 | 不调用的计算 |
|---|---|---|
| project | 两份原 F 完整 typed 读回；五次原 `aggregate_column`、十份原 R 完整读回；五列顺序归一/合成；一次 W→F32；候选非同字时八 Linear、八 pool | 新 foundation、processor、codec、native、autograd、目标体读取均 0 |
| trial | 一次新 N2：2 root、16实际 active child、256 ticks、18完整输出、72 serialize、152 decode、144 visible、18 reward、8 LIN、47 CE/94原CE调用 | 新 foundation、Torch、VJP、额外候选、SSE terminal 均 0 |

`NO_WORD_CHANGE` 分支仍读完十 R 并保留完整五列与候选；其新 Linear/pool 为 0，不准入 trial。没有把失败短前缀改记为成功矩阵。

## 2. 张量与完整返回的确定字节界

设固定模型实际 W 为 `(768,d)`，入口要求 `1≤d≤2048`；每个原 cache 的 token 数 `1≤T≤1024`。

| 完整对象 | 最多字节 | 公式 |
|---|---:|---|
| 原或新 F32 W、一个 R 的 F32 partial | 6,291,456 | 768×2048×4 |
| 一个完整 F64 合并梯度/方向/trial64/实际差 | 12,582,912 | 768×2048×8 |
| 一个固定 tower H | 8,388,608 | 1024×2048×4 |
| 一个新 hidden | 3,145,728 | 1024×768×4 |
| 一个 mask | 4,096 | 1024×1×4 |
| 一个 pool 完整五字段 | 10,248 | mask+count+pooled+norm+unit |
| 一个模态 raw/unit 原词 | 6,144 | 2×768×4 |
| 一行四模态 F64 embedding | 24,576 | 4×768×8 |

单独 W、F64 列和 H 均小于继承的 16MiB whole blob 上限。每个原 mode 独立捕获，最多包含 H、mask、old hidden 与 pool；保守把两份 mask 都算入仍小于 12MiB。不能把八 mode、五完整列和所有旧 R 原图合成一个 logical graph。本实现分别保存每个完整返回，最后使用真实 pin/ACK 引用；未裁剪 tensor/tape、别名或中间值。

`sw.proposal` 保存五个完整 g 视图及工作向量。仅其显式长 F64/F32 数组可按至多 16 个最大 F64 数组加 8 个最大 F32 数组粗界，低于 256MiB；这不是整个 Python/Torch/读回器 RSS 界。typed 图对象、原图解析、Torch 动态库、环境 inventory、完整源、压缩器和 OS 开销另在实际 AS 门内受限。project 的 16GiB、trial 的 3GiB 是拒绝/终止门，不是已经证明足够的经验结论。

## 3. 来源读回与 I/O

原 desktop contract 把 shared tree 限为 50,000 个目录项、6GiB 完整文件、8MiB inventory。project 在计算前后各做一次原完整 inventory，因此仅此两遍原文件 body 读取上界就是 12GiB；不能把新16调用的算术量当成总墙时。原 preparation archive 上限32MiB，before/after 均按原 `full_archive=True` 核 ZIP、成员和原输出文件。

原 F/R journal/typed 读取仍使用完整原 reader，所有同点、raw seed、shared W、最终 partial 与 full EOF/SHA 门保留。root 在启动前应据真实两 F/十 R 的 journal/member 大小和现有磁盘进行预检；不能由旧一次 PASS 推断本包环境读取和全档收尾必在预算内。

新 root review 可包含最多96个真实小原件，每件≤16MiB、总≤64MiB；baseline RESULT/INDEX/BINDING 各≤16MiB。原 provenance 大档由 root 的完整独立 admission 固定，不在这里伪装成全部已重新扫描。

## 4. 写入/归档硬界

继承 GH 完整 typed sink：24GiB evidence、23GiB unique raw、16384 entries、200000 files；单文件64MiB、单 blob16MiB、单 graph pool32MiB/node2MiB、最多8parts。完整 `INDEX`/readback与失败 prefix 沿原语义保全。metadata writer 独立≤128件、每件≤64MiB、合计≤128MiB。

归档由原 `make_archive` 实际统计并硬限制≤25GiB；不使用压缩率预测。每阶段先检查64GiB实际可用磁盘，完整来源保留和其它任务占用仍由 root 单独核定。已有输入不删除，原档不覆写。

此 profile 明确不适配 public600 的32MiB artifact或旧CPU600；也不把 desktop F/R 的96MiB archive和1380s profile挪作新阶段授权。新normal的3300/4800s、16/3GiB和实际执行权限必须由 root 另行准入。

## 5. 关闭与失败语义

work handler 首先固定并武装不可捕获截止 `min(entry+total, first_close_time+close)`，再抛工作超时。后续 finally、source核查、ZIP关闭、receipt以及stdout flush都不延长期限。截止直接 `_exit(124)`，阻止异常展开中的隐式重I/O；已启动的唯一数值worker会被终止。

CPU硬限制、内存限制、磁盘错误或到达截止只保证此前已ACK的完整durable前缀，不保证最后ZIP/receipt能产生。任何真实返回遇到大小门时，不能删字段后重称相同返回。两阶段均不自动重试、不在旧key重跑。
