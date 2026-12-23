# 已审自然原件到完整 typed law 的只读入口

`law_driver.py` 将已经通过固定 `b86afcde…` 独立审计的**同一个原始 science ZIP**，逐批转成 `5eb39b93…` 转换器定义的完整模型律。这是原件后处理和接口接线资格，不是新增训练、生成、质量实验或 Bellman 数值求解。

## 输入与身份链

调用者分别给出原私有 `AUDIT_RESULT`、原 ZIP 和本 driver manifest 的外部 SHA256。driver 检查完整审计的 `passed`、十一源身份、原 ZIP 大小／成员数／总原字节，再由已冻结 `audit_bundle.Bundle` 对同一 ZIP 做完整 CRC、逐成员哈希和 Store manifest 核验。外部固定的已通过审计是可信输入；任意自行编造的 JSON 不会因为写了 `passed=true` 就获得独立鉴证意义。

入口另外绑定原始生成器的完整源码副本、ENTRY、21 源 core snapshot，以及全部初始／提案 checkpoint 原字节和 layout。checkpoint 的有限性及参数盒检查沿用既有独立审计，这里不重新解码参数值，也不重演初始化、梯度、投影或优化器。每次后处理结束仍完整重哈希 ZIP，重读原 audit，并核对 driver、转换器和十一 reader 的源码身份。

pilot 必须且只处理 `pilot/train_actual` 的八棵树。train 固定处理下列七批，每批八棵树：

1. `train_initial`；
2. `round_01/actual` 至 `round_04/actual` 的全部四批提案；
3. `eval_initial`；
4. `eval_final`。

四个提案均完整转换，包含被原接受门拒绝的提案。最终评估所用的 checkpoint 通过原始四轮保留链绑定，不能直接取最后一个提案。该入口不重新判断 CE 接受门，不根据结果删批次或重选模型。

## 保留的内容

每棵树输出一个完整 JSON typed-law record，包含原树 JSON 的精确字节、模型／来源身份、82 个 occurrence 状态、45 个条件动作律、81 个联合分支和 73 个终端。每批只建立一次八树公开历史一致性核验，保存全部 72 个决策 occurrence 的分组。不同批次的历史不在这里合并；隐藏 context、目标和 innovation 不加入 actor 可见状态。

目录还保留原 audit 全字节、全部依赖源码快照、原 checkpoint／layout 身份、输入和源码前后身份、逐文件输出 manifest。所有目录／文件以私有权限新建，不能覆盖已有输出，不能在不可变源目录下写入。原科学 ZIP 保持原处，driver 不移动、删改或释放它。

转换失败时，已经完成的 typed laws 原样保留，输出失败回执和完整异常文本，并继续尝试适用的原件及源码后核。每个文件在创建前即登记写入意图；创建后发生短写、flush 或 fsync 失败时，不删除其实际前缀。最终目录清单扫描并哈希每一个实际文件，区分完整、写后改变、partial/unconfirmed 与未登记文件，不能只遍历成功写入列表。原件／结果有明确大小及数量上限，完整私有目录上限为 128 MiB。这是本地后处理容量界，**不是**云端传输配额，也不表示已取得新的大产物上传能力。

## 调用形式

在替换示例中的外部身份和私有路径后执行；输出必须尚不存在：

```text
python law_driver.py
  --audit /private/original/AUDIT_RESULT.private.json
  --audit-sha256 <调用者固定的原审计SHA256>
  --archive /private/original/scientific_results.zip
  --archive-sha256 <同一原科学ZIP的SHA256>
  --source-manifest-sha256 3ca1686a56204e658c8b02fb107e9044e23c9510d0926e1ae153de459f163369
  --output /private/derived/new_typed_laws
```

v2 的 `RESULT.private.json` 是不可变的转换内容，固定写 `passed=false`、`finalization_pending=true`，另用 `conversion_passed` 表示转换及输入后核是否通过。先保存这个内容，再建立完整 `OUTPUT_MANIFEST.json`，最后才写 `TERMINAL.private.json`。只有 terminal 的 `passed=true/finalization_complete=true`、其内容与清单描述符的字节／SHA 完全一致、目录除清单及 terminal 外恰被清单覆盖、全部写入完整未变且没有 `FINALIZATION_FAILURE.private.json`，才是成功终态。stdout 也只在这个过程完成后报告最终状态。

`RESULT`、目录清单或 `TERMINAL` 的写入／核验异常，另外保存 passed=false 的 `FINALIZATION_FAILURE.private.json`、完整异常和当前 `FAILED_OUTPUT_INVENTORY.json`。该失败记录覆盖任何看似成功的原 terminal，不能由调用者忽略。例如 terminal 的全部 JSON 字节已写出但 fsync 失败时，原文件保留并标为未确认，不能据其内容中的 true 接受。更多写入也失败时，完整异常发送 stderr，原目录保持原样；任何程序都不能在物理存储不可写时保证新增字节落盘。执行接口继承原 reader 的 POSIX 单链接、无 symlink 路径和 `O_NOFOLLOW` 契约。

## 源码与合成资格

旧四文件闭包 `280350d18b4ed22681ea2fec78281c0edcd54584cc5cd321c962072aa28787ff` 的八项资格及约 3.11 秒原回执仍保存在 `evidence/driver_synthetic_v2/QUALIFICATION.json`。它覆盖完整 56 树训练日程、八树 pilot、被拒绝的最后提案、外部身份、checkpoint 置换、批次遗漏、路径、异常组与输入后核。它只资格其当时源码，不重新标成新版本已执行。

在旧版本真实 pilot 已成功转换后，静态 peer 发现上述两个通用异常保留缺口。旧六份源码／协议／说明完整保存在 `history/driver_280350_before_retention/`，真实 pilot 原件保持不变，不为修复重做真实转换或神经科学。新五文件闭包为 `3ca1686a56204e658c8b02fb107e9044e23c9510d0926e1ae153de459f163369`，另执行六项标准库 focused 故障注入资格，首次通过约 1.21 秒；回执位于 `evidence/driver_retention_v2/QUALIFICATION.json`。覆盖正常新 completion 门、创建后短写、全部字节写出后 fsync 失败、finish 检测已变文件、RESULT 半写和 TERMINAL fsync 失败；全部失败原件完整保留。旧八套不重复，科学规则、控制数学、质量选择和原模型／reader 均不变。合成的原审计／runtime 声明明确为 mock，本修复未读真实自然 bank 或 outcome。

第一次资格在构造任何 archive 或 typed law 前因 source-only fixture 路径假设错误而失败，完成检查数为零。旧四源和 manifest、原失败回执及日志均保留；修正只是将 fixture 路径改为显式 `--core-snapshot`，仍按原固定 snapshot SHA 和全部源码字节校验。没有隐藏第一次失败，也没有改变 typed-law 核心、科学定义或容差。

该入口不构造跨 context 的可观测后验转移律，不创建 iid 样本，不向生产 Rust `JointWorldModelV1::fit` 填充伪观察行，不声称执行了模型 head／隐藏状态轨迹，也不产生可执行全局最优 actor。全部记录继续标记 `authority=DENY_ALL`。
