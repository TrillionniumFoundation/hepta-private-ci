# Bank12：完整输入存储的实际有限资格

## 实际结果

原冻结本地owner与worker各启动一次，退出0；4个正常例、8个拒绝例全部通过。worker检查424个谓词，Root仅读取保存产物完成1015项身份、完整字节及坐标核验，没有重跑候选。

170份完整二进制字段共339832 B：原fixture195192 B、实际bank104704 B、156个已返回token39936 B。全原坐标、padding、signed zero、拒绝前缀及源码/解释器前后身份均接合；factory开始10次/返回4次，token开始157次/返回156次。

## Colab与本地执行分别保留

优先提交的正常Colab请求在runtime归属门被拒绝，runtime_submit_attempts和kernel_submit_attempts均0，provider state为not_dispatched。本地采用的是此前独立冻结的一次性有限资格；没有把云拒绝写成科学成功。

## 范围与文件

本资格闭合输入存储、坐标恢复和固定拒绝路径，尚未执行Torch、模型、训练或NDU控制。真实48张量消费是后续独立Q2资格。

Hepta_NDU_R383_Bank12_Actual_Evidence.private.zip含19件完整产物：原运行源/冻结、原两流、外部owner回执、Root保存核验源/结果和完整云控制证据；每件字节及SHA在MANIFEST内。ROOT_SAVED_VERIFY.py只是保存结果核验器，首次执行原件也在压缩包内。

Library留存：libfile_fde3_f-4f0cb36153d0819181e04bd01d6cc330_8da960a3c0b48191a74898256d846263；归档255172 B / SHA256 341e679ff7a76598c45d215a54521c95f0d1b895053b3e146994d1e39d69659d。
