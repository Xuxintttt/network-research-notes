# 问题怎样从软件里长出来

[返回目录](README.md) · [复现指南](REPRODUCE.md) · [九问短答](DEFENSE.md)

续篇[《第十问》](notes/10.md)从本地源码快照回放同一个函数的六次变化。另附[逐版记录和对照实验](history/README.md)。

这里按证据的先后重建技术决策。没有把后来得到的定理倒填成当时选型的理由。仓库里的版本和日志可由读者直接核对。关于项目约束和操作经过的叙述来自开发记录的脱敏归纳，未公开原始会话。文中的取舍分析包括本次复盘，不声称保存了所有当时的想法。

## 从一次停顿开始

**作者观察与约束。** 空闲时能用，工作或下载时有时很慢。桌面端和命令行工作不能只保一个。需要一次范围明确、能回退的试用。最先得到的是使用场景，尚没有定位到 TCP 缺口。

**怎样缩小问题。** 先分清桌面工作台、虚拟环境控制、代理出站和真正的 SSH 传输。保留节点，给按代理 TCP 分离传输加一个可选开关，能直接改变两条流是否共享外层连接。增加保活主要回答旧连接是否还能响应。只调大时间限制能降低提前放弃的次数，却不能单独识别原因。没有做过 WireGuard 与 SSH 的受控优劣比较。

**留下的证据。** [2026 年 12 月 8 日的 P1、I1、P2](https://github.com/Xuxintttt/ssh-multiplexing-study/blob/ba6706e5f4c2c0e01046895fa690694ae9d7e5fe/data/README.md)留下了 64 对探针。独立侧也有一次转场超时，空载时还有额外开销。另一次[实际部署验收](https://github.com/Xuxintttt/duskrain-networkfix/blob/e34a4768d1331a35f7c89c069e3d891ee17c3dcf/docs/validation.md)有 57/58 次 HTTPS 成功和 3 次命令行实际请求。两组样本没有合并。后来写论文才引入固定规模随机池，复盘时又找到了 Solo 使用三槽轮转的具体实现。

**这次多做的一步。** 用两个已预热的 SSH 传输，把暂停精确放在发送端。此时干扰也能发生。这使历史记录至少有两种可行解释。下一步需要把发送前等待、后段已经抵达却未交付、独立探针共同变慢放在同一轮观察。

## 从双机协助到单机许可

**作者提出的约束。** 失去可信出口时不能静默回退直连。同名热点换了网段后，自动重新取址也不能撤掉保护。还有一个独立问题。整机业务关闭时，事先配对的管理端是否仍能协助恢复？

**怎样选择。** 仅根据 Wi-Fi 名称判断变化会错过同名热点的地址变化。对每一次 SSH 超时都重新获取地址又可能把上游抖动引入局域网。4.7.3 采用本地证据积累、短时独占取址、回到关闭态、再核验的顺序。4.7.4 另行处理 SSH 进度和解析预算。两次改动服务于不同故障。配对管理不是常规业务许可的一部分，必须逐态检查地址表与服务身份。

**一条不利记录。** 在一次 4.7.4 安装阶段，维护记录的 308 次观察中有 1 次复合指标报告 unprotected，缺少逐项字段。后来候选稳定期 275 次、回退窗口 88 次、最终安装 75 次、最终稳定期 177 次，所记 PF、默认丢弃、网络位置和标记等读回均匹配。这些是内部抽样，不是独立持续抓包。一次异常不能直接记作泄漏，也不能用后来结果抹去。仅公开计数，不提供带设备信息的原始维护日志。

**尚未完成。** 无第二次实体同名热点切换的全链路对照。没有在真实 DHCP 客户端和独立物理观测点联合复验 Option 121。受保护续租、规则生成、真实网络切换是三种证据。

## 从启动许可到旧流反例

**作者的修正。** 讨论 Windows 版时，作者要求把内核判断真正做成实验，把蓝屏风险留在虚拟机中。已有用户态阻断能力仍保留为对照。单纯看到桌面被阻断，不能据此声称已验证内核级许可到期。

**实现与反例。** 先在 ALE 做建连判断，再保持策略不变等待票据过期。旧连接仍可返回 ECHO。这条结果促使实验把下一次数据处理单独拿出来测试，并与用户态拥有者撤销、进程退出作对照。[原实验说明](https://github.com/Xuxintttt/MiniGate-Solo-Windows/blob/29bf4a277f4fdac42439b67dd6ab76d8946d5d93/docs/verification.md)保留了合成程序、精确四元组和虚拟机范围。两次回放使用原日志，没有新增内核数据包。

**问题如何变成数学模型。** “系统是否已经失效”“控制器能否知道”“执行点到底还放不放”需要分开。作者提出有限状态、禁止转移、失效时的行为和执行位置问题。原论文用相容历史和签发后危险图表达这些约束。本次又发现，观测滞后若允许跨状态，安全期限必须重新求解。服务器确认回执丢失正好给出相同观察下不同真实状态的工程例子。

## 哪些仓库提供了哪些证据

基准为整理时的 11 个公开仓库，含两篇原预印本。以下链接固定到本次核对的提交。[机器可读版本清单](data/sources.json)不含后来新增的本文集和个人主页。

- [DuskRain NetworkFix](https://github.com/Xuxintttt/duskrain-networkfix/tree/e34a4768d1331a35f7c89c069e3d891ee17c3dcf)提供逐连接开关、配对探针和试用记录。
- [Claude-Cage-custom](https://github.com/Xuxintttt/Claude-Cage-custom/tree/9aa3fb98b2cef8125339c9d21822296be8992683) 与 [Claude-Cage-Workbench](https://github.com/Xuxintttt/Claude-Cage-Workbench/tree/1904b699014ee59af81fabc9d58e748baa5612be)分别保留 custom.4 和 custom.5 工作台演进，属于下载、任务与恢复的使用背景。上游项目贡献另见各自来源说明。
- [Claude-CPP-Desktop](https://github.com/Xuxintttt/Claude-CPP-Desktop/tree/126c9bb010f0808fca80b4a09bf0898607dea19e)是桌面构建线。[MiniGate-Dual-Host](https://github.com/Xuxintttt/MiniGate-Dual-Host/tree/764959ab1a932a2ede79835cde311f760d1cc941)是 Windows 控制端与 Mac 客户端的双机线。历史名称重叠不表示构建相同。
- [VNC-CPP-Assist](https://github.com/Xuxintttt/VNC-CPP-Assist/tree/9d8b0c187e7a60f0248d7df43e304c651f99a323)提供受邀协助背景。配对、发现、实际管理会话要逐层验证，不能拿它替代出口证明。
- [MiniGate-Solo-Desktop 4.7.2](https://github.com/Xuxintttt/MiniGate-Solo-Desktop/tree/5d1b0c26bac30c76441317ea66616b0725b0bf95)提供较早快照。[MiniGate-Solo 4.7.3](https://github.com/Xuxintttt/MiniGate-Solo/tree/6c7e1bd42c0252df2f53fa3f65202c2633bb2818)和 [4.7.4](https://github.com/Xuxintttt/MiniGate-Solo/tree/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0)为同一仓库中的恢复与后续复核版本。原许可论文的规则案例另固定在 [4.7.0](https://github.com/Xuxintttt/MiniGate-Solo/tree/fd0fc5d4a0ac2c738dbb141534bc3c330cd20beb)。
- [MiniGate-Solo-Windows 0.3.0](https://github.com/Xuxintttt/MiniGate-Solo-Windows/tree/29bf4a277f4fdac42439b67dd6ab76d8946d5d93)提供离线虚拟机证据。它与 Mac 版是不同实验边界。
- [SSH 论文](https://github.com/Xuxintttt/ssh-multiplexing-study/blob/ba6706e5f4c2c0e01046895fa690694ae9d7e5fe/paper.md)提供原模型和数据。[许可论文](https://github.com/Xuxintttt/network-isolation-leases/blob/cc7486de0d90146644ba3fb3351bf5fb7418509f/paper.md)提供部分观测、必发义务与故障模型。两篇论文也不构成对软件的第三方认证。

## 谁完成了什么

作者提出真实使用目标、可接受的改动边界、保留回退和隔离实验要求，反馈实际行为，提出九组问题，并要求让证据可受质疑。Codex 协助沿源码定位、实现与回放测试、整理日志、推导和校核公式、拟写与排版。上游软件、协议规范、操作系统平台和已有学术方法归各自作者。仓库证据只支持具体版本上的可核对结果，不用于推断任何个人独立完成了全部源代码或理论证明。

## 可共同完成的实验

1. **随机化的固定池实验。** 在一个二进制中比较独立均匀、轮转、按业务类别隔离及逐连接新建。固定到达计划、下载上限、冷暖状态和资源计价，按完整试次重复。若轮转间距能预测同槽而均匀模型系统性失配，就应保留两套模型。
2. **存量流与启动期的外部观测。** 把本地批准、包实际越过独立观测点和服务端收到分别时间戳化。包含早启动、失效、空闲、重传、重启和地址变化。用无保护的合成阳性对照证明仪器确实看得见标记，避免拿没有流量当成功。
3. **有延迟的签发。** 对每种消息记录采样时间、可验证年龄、网络代次和可见性。把未到达消息、撤销滞后和切换边写入模型。先测哪个观测可以排除最危险的相容历史，再确定是否值得增加检查频率。

这些是后续研究计划。没有把尚未完成的真实设备试验折算为通过率。
