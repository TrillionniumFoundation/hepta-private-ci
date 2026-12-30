# 离线移动查询的观测核验方案

只在隔离的 Robolectric 4.14.1 Android 15 JVM 自建 Activity 上运行。测试不申请权限、不连接 ADB 或真实设备。Android 可见的 TextView、Button 和 ImageView 组件是观测边界，读出的是组件树与图像资源，不能声称读到了屏幕合成像素。HIA 使用相邻 action_semantic_v2 的已有 8 位权重、门槛、绑定和本机编译检验。控制器继承 action_mobile_read 的两层选项定位、重新观察、一次晚移重试和返回检查。

1. 对八个旧固定表记录、相同八个名字的两批确定新值，各做以下全部场景。新值依靠指定批次和行号在原值上叠加 1 至 17 秒，控制器不接收批次、行号、场景、真值或未来界面。真值在全部轨迹封存之后独立从 HTRBR001 的第三列和批次产生。另加四个越界请求。每个任务均从首页开始，结束也须回到首页。
2. 首页、列表到详情保留旧文字双表示 T。图像 P 为 ImageView 的双色条带，名称首字母与长度各重复一份。J 为额外一页 Journal 里的完整名称与两个秒时间戳之差。三路共同源于同一合成事实，分别在不同静态表或编码上注入错误，独立故障仅为试验假设。对于首字母相同的开放集合不承诺绑定，本实验的名称域限定八个可区分名字。
3. 全部固定场景为 stable、move、late、missing、duplicate、disabled、wrong_listener、discord、coherent_error、image_error、image_damage、image_alias、journal_error、journal_alias、journal_absent、joint_text_image、joint_text_journal、joint_image_journal、joint_all、different_errors、shared_binding。联合数值错统一 +3，different_errors 为 +3／+4／+5，shared_binding 保留请求身份但三路值共同换到下一个条目。shared_binding 中相等结果按值计。故障条件只传给应用。
4. 主臂 hia 为同一身份下的两票多数。先看 T、P，相同立即返回，否则进 J。名称不符的单模态记缺失，不参与数值投票。direct 用纯整数加权和取代本机 HIA 门，其他全同。strict 要求三票全齐全同。legacy 仅查旧 T。pair 要求 T、P 全齐全同。no_id 去掉 P、J 身份检查。stop 全停手。HIA 仅定位控件和判断读数票对可用性，未涉及学得的视觉 OCR 或文本生成。按钮派发限定在 Activity 自身根控件，最多 32 次界面交换，至少核对最终回到首页和每次恰有一个应用点击回调。
5. 每臂每条件报全部分母、正确、错误、拒绝、净值（正确 − 4 × 错误）、观察、点击、累计 HIA 门和翻阅 J 的次数。主臂和直接臂比较全部观测、路径、决策。关联错误和损失保留。首字母错绑专门叠加文字失效，检测去身份对照会否将错误的值作为第二票。保留至少一组成对完全相同观测、真值不同的例子，用于界定闭环上限。

批次为 0 秒、3 秒、1+((13i+7) mod 17) 秒，i 从零开始。image_alias / journal_alias 均使 T 与错名通道共同 +3。其余单模态写坏只影响自身。三票策略的旧命名不扩展。字符条以两行 136 个灰度样点读取，头部 1、7 位编码、0、127 位一元码，两行相同才接受。批次 1 的 stable 对照批次 0 的 joint_all 校验全轨迹同观测。
