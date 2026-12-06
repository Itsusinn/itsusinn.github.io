---
title: Pantheon：互联网拥塞控制研究的训练场
date: 2026-12-06
slug: pantheon-congestion-control-training-ground
authors:
  - ihsin
categories:
  - 计算机网络
draft: true
---

# Pantheon：互联网拥塞控制研究的训练场

原文发表于 USENIX ATC 2018（2018 USENIX Annual Technical Conference, July 11–13, 2018, Boston, MA, USA, pp. 731–743）。本文为中文译文，原文及图表的权利归原权利人所有。

Francis Y. Yan<sup>†</sup>、Jestin Ma<sup>†</sup>、Greg D. Hill<sup>†</sup>、Deepti Raghavan<sup>¶</sup>、Riad S. Wahby<sup>†</sup>、Philip Levis<sup>†</sup>、Keith Winstein<sup>†</sup>

<sup>†</sup>斯坦福大学（Stanford University）；<sup>¶</sup>麻省理工学院（Massachusetts Institute of Technology）

互联网传输算法是网络应用性能的基石。然而，诸多现实挑战使得以可复现的方式评估新思想与新算法变得十分困难。本文提出 Pantheon——一个作为社区“训练场”（training ground）的系统，服务于互联网传输协议与拥塞控制研究（`https://pantheon.stanford.edu`）。借助 Pantheon，网络研究者既可以受益于、也可以贡献于一套公共的基准算法集合、一个共享的评估平台以及一个公开的测试结果档案库。

我们通过三项成果展示 Pantheon 作为研究工具的价值。首先，我们报告了一项基于超过一年实测数据的测量研究，表明随着路径动态特征的变化，不同拥塞控制方案的相对性能会出现剧烈波动。其次，Pantheon 能够生成经过校准的网络模拟器（calibrated network emulators），捕捉真实互联网路径的多样化性能特征，从而支持可复现且快速的实验，并高度近似真实世界的测量结果。最后，我们介绍 Pantheon 在新型拥塞控制方案研发中的贡献：其中两种方案发表于 USENIX NSDI 2018，此外还包括数据驱动的、基于神经网络的拥塞控制方案——它们可以在模拟器上训练，并在真实互联网上取得良好性能。

<!-- more -->

## 1 引言 {#introduction}

尽管经历了三十年的研究，互联网拥塞控制与传输层协议的开发依然是计算机网络领域的基石性难题。拥塞控制最初的动机是为了避免灾难性的网络拥塞崩溃 [22]，但在今天，它肩负着更多职责：在相互竞争的应用之间分配容量、最小化延迟及其抖动，以及优化更高层的应用指标——例如视频卡顿重缓冲、网页加载时间、数据中心批处理作业的完成时间，乃至用户在网站上的留存与交互意愿。

过去，主流传输协议和拥塞控制方案通常由学术研究者设计 [18, 22]，并在学术网络或其他小型测试床上验证，随后再向整个互联网推广部署。然而，当今的互联网环境远比以往更加多元，学术网络上的研究结论越来越难以泛化到现实场景中——例如以 80 Gbps 速率推送视频流的 CDN 节点 [26]、处于过载移动网络中的智能手机 [8]，或连接到家庭 Wi-Fi 网络的安防摄像头。

因此，大型互联网系统的运营商开始在内部自主研发新的传输算法。运营商可以将实验性算法部署到其线上流量的一小部分上（即便如此仍服务于数百万用户），在性能超越现有协议后逐步改进并扩大部署范围 [1, 7, 24]。不过，这类结果在大型服务运营商之外很少具备可复现性。

在这些运营商之外，研究通常在更小的规模上进行，同样可能难以复现，并且面临自身特有的挑战。研究者往往每次都要重新搭建测试床——挑选具有代表性或值得关注的网络路径进行实验——还必须与“软件腐化”（bit rot）作斗争，去获取、编译并运行文献中的已有算法，以便开展公平对比。即便如此，所得结果仍可能无法泛化到更广泛的互联网环境。学术文献中这一模式的典型例子包括 Sprout [42]、Verus [43] 和 PCC [12]。

本文介绍 Pantheon：一个面向端到端网络系统——特别是拥塞控制方案、传输协议和网络模拟器——的分布式协作研究与评估系统。Pantheon 包含四个核心组成部分：

1. **一个不断扩展的传输协议与拥塞控制算法软件库**，每个算法均通过持续集成（CI）系统验证可编译和运行，并暴露统一的接口以启动或停止一条全速流（full-throttle flow）；
2. **一个部署在全球无线和有线网络上的多样化节点测试床**，包括位于斯坦福（美国）、瓜达拉哈拉（墨西哥）、圣保罗（巴西）、波哥大（哥伦比亚）、新德里（印度）和北京（中国）的蜂窝网络节点，以及上述所有地点加上伦敦（英国）、爱荷华（美国）、东京（日本）和悉尼（澳大利亚）的有线网络节点；
3. **一组网络模拟器**，每个模拟器都经过校准以匹配两个节点间某条真实网络路径的性能表现，或用于刻画某种病态（pathological）网络行为；
4. **一套持续测试系统**，定期在真实互联网的测试床节点对之间（涵盖部分无线路径与全有线路径）以及每个网络模拟器上，在单流和多流场景下评估 Pantheon 中的所有协议，并将产生的数据包轨迹（packet traces）和分析结果公开归档至 `https://pantheon.stanford.edu`。

Pantheon 的校准网络模拟器旨在化解协议设计者在“实验真实性”与“可复现性”之间面临的张力。仿真器（simulators）和模拟器（emulators）具有可复现性并支持快速实验，但往往无法捕捉真实网络中的关键动态特征 [15, 16, 31]。为了解决这一矛盾，Pantheon 生成与真实互联网路径相校准的网络模拟器，并采用一种全新的评价指标（figure of merit）对其进行评分：即它在多大程度上能够准确复现一组传输算法的性能表现。该指标不执着于模型中是否显式包含某种具体现象（如抖动、丢包、乱序），而是直接衡量一组算法在模拟网络上运行的端到端性能统计量（例如吞吐量、延迟和丢包率）与同一组算法在真实网络路径上运行的对应统计量之间的吻合程度。

受计算机视觉领域 ImageNet [11, 17] 成功的启发，我们相信，一套公共的可运行基准集合、持续的实验与迭代改进，以及公开的结果档案库，将推动更快的创新和更高效、可复现的研究。独立研究团队的早期采用已经提供了令人鼓舞的证据，表明这一方向正在取得成效。

**主要成果总结：**

- 通过分析 Pantheon 超过一年的测量数据，我们发现传输协议的性能会随网络路径类型、瓶颈网络及时间发生剧烈变化。没有任何单一的现有协议能在所有场景下都表现良好。此外，许多协议的实际表现与其作者预期和文档描述存在偏差（第 4 节）。
- 我们发现，仅需少量网络模拟器参数（瓶颈链路速率、等时或无记忆数据包到达间隔模式、瓶颈缓冲区大小、随机逐包丢包率以及传播延迟），便足以复现多样化传输协议库的性能表现（各协议在模拟器上的吞吐量与延迟与真实世界平均误差在 17% 以内），且无论在自然交叉流量还是合成交叉流量下均成立。这一结论与计算机网络领域的某些传统观点相悖——后者侧重于构建高度精细的网络模拟器（内置用于建模抖动、乱序、交叉流量到达与离开、MAC 层动态等机制），却未能回答如何配置模拟器以精确建模真实网络，以及如何量化模拟器相对于目标网络的整体保真度（第 5 节）。
- 我们介绍了三种将 Pantheon 作为共享评估测试床的拥塞控制新方法，这让我们对 Pantheon 作为社区资源的长期价值充满信心。其中两种来自与本文作者独立的研究团队，并发表于 USENIX NSDI 2018：Copa [2] 和 Vivace [13]。同时，我们也介绍了我们自己基于神经网络的数据驱动拥塞控制设计——它们可以在 Pantheon 的模拟器集合上进行训练，进而在真实互联网路径上取得良好性能（第 6 节）。

## 2 相关工作 {#related-work}

Pantheon 受益于数十年来互联网测量、网络模拟、传输协议和拥塞控制方案领域的深厚积累。

**互联网测量工具。**PlanetLab [10]、Emulab [40] 和 ORBIT [30] 等系统为研究者提供了用于测试传输协议及其他端到端应用的测量节点。PlanetLab 在 2004 至 2012 年间得到广泛使用，鼎盛时期拥有数百个节点，主要分布在全球配置良好的有线学术网络中。Emulab 则允许研究者在可配置的网络模拟器以及办公楼内的 Wi-Fi 链路上运行实验。

尽管这些系统侧重于让研究者借用节点并运行各自独立的测试，Pantheon 则运作在更高的抽象层次上。Pantheon 提供了一套统一的社区软件包，研究者可以向其中贡献自己的算法。任何人都可以运行该软件包中的任意算法（包括在 Emulab 或任意网络路径上运行），同时 Pantheon 还维护了一个公共测试结果档案库（包含原始数据包轨迹），汇总了脚本化对比实验的结果。

**网络模拟。**拥塞控制研究长期依赖网络仿真器（如 ns-2 [28]）以及实时模拟器，例如 Dummynet [6, 33]、NetEm [20]、Mininet [19] 和 Mahimahi [27]。这些模拟器提供了越来越多的参数和机制来重现不同的网络行为，例如流量整形器（traffic shapers）、流量管制器（policers）、排队策略、独立同分布（i.i.d.）或自相关的随机丢包、乱序、比特错误以及 MAC 层动态特性。然而，如何合理设置这些参数以模拟某条特定的目标网络，仍然是一个悬而未决的问题。

一类研究致力于提升模拟器的精度，即提高对小尺度效应建模的细节程度与保真度（例如，“影响模拟器准确性的有两个方面：系统模型的精细程度，以及软硬件复现模型所计算时序的紧密程度”[6]）。Pantheon 采取了不同的视角，转而从“模拟器在多大程度上能够重现一组传输算法的性能”这一维度来定义准确性。

**拥塞控制。**互联网拥塞控制拥有深厚的文献基础。早期的 DECBit [32] 和 Tahoe [22] 算法响应来自网络的 1 比特反馈，根据确认（ACK）和丢包来增减拥塞窗口。近年来，研究者尝试将协议设计过程形式化，根据目标函数以及关于网络与工作负载的先验假设来自动生成拥塞控制方案。Remy [37, 41] 和 PCC [12] 代表了两种不同类型的“学习型”方案 [35]：Remy 使用离线优化器，基于网络仿真生成决策树以优化全局效用得分；PCC 则使用在线优化器，根据丢包和 RTT 采样调整发送速率以最大化局部效用得分。在本文的研究中（第 6 节），我们探讨是否能够从第一性原理出发，快速训练出一个在真实互联网路径上也能取得良好全局性能的算法。

## 3 设计与实现 {#design-and-implementation}

本节介绍 Pantheon 的设计与实现。Pantheon 是一个能够在多样化网络路径上自动测量众多传输协议和拥塞控制方案性能的系统。通过让社区在真实网络路径上以脚本化的对比测试反复评估传输算法，并将结果发布到公开档案库中，Pantheon 旨在帮助研究者更快速、更可复现地开发和测试算法。

下文将展示 Pantheon 的多项用途：在真实网络上对比现有拥塞控制方案（第 4 节）；校准能够准确复现真实性能的网络模拟器（第 5 节）；以及设计和测试新型拥塞控制方案（第 6 节）。

| 标签（Label） | 方案（Scheme） | 代码行数（LoC） |
| --- | --- | ---: |
| Copa | Copa [2] | 46 |
| LEDBAT | LEDBAT/µTP [36] (libutp) | 48 |
| PCC | PCC<sup>†</sup> [12] | 46 |
| QUIC | QUIC Cubic [24] (proto-quic) | 119 |
| SCReAM | SCReAM [23] | 541 |
| Sprout | Sprout<sup>†</sup> [42] | 46 |
| Tao | RemyCC “100x” (2014) [37] | 43 |
| BBR | TCP BBR [7] | 52 |
| Cubic | TCP Cubic [18]（Linux 默认） | 30 |
| Vegas | TCP Vegas [5] | 50 |
| Verus | Verus<sup>†</sup> [43] | 43 |
| — | Vivace [13] | 37 |
| WebRTC | Chromium 中的 WebRTC 媒体传输 [4] | 283 |
| — | FillP（开发中） | 41 |
| Indigo | LSTM 神经网络（开发中） | 35 |

*图 1：Pantheon 支持的传输方案（第 3.1.1 节）及本文图表所使用的标签。表中列出了实现统一抽象的 Python、C++ 或 JavaScript 封装脚本的代码行数。标记 † 的方案经过修改以减小 MTU。*

### 3.1 设计概述 {#design-overview}

Pantheon 由三个部分组成：（1）一个软件仓库，包含指向各传输协议实现的引用，每个实现都经过封装，以“全速流”（full-throttle flow）这一抽象暴露统一的测试接口；（2）一套测试基础设施，负责在脚本化场景中运行传输协议、对网络进行测量插桩以记录每个数据包的发送与接收时间，并允许位于网络地址转换器（NAT）之后的节点发起连接；以及（3）一个全球网络节点观测网络，支持在各种不同路径上开展测量。下面逐一介绍。

#### 3.1.1 暴露统一接口的传输算法集合 {#collection-of-transport-algorithms}

为了在同等条件下公平测试每个传输协议或拥塞控制方案，Pantheon 要求所有方案都暴露同一个测试抽象：一条持续全速发送的流，直至发送端进程被终止。这一接口的简洁性让我们（以及目前为止的一些外部贡献者）能够为多种方案编写简单的封装脚本并将其贡献给 Pantheon，但同时也限制了系统所能执行的评估类型。[^1]

图 1 列出了当前支持的方案，以及暴露所需抽象的封装脚本规模（以代码行数计）。除三个方案外，其余所有方案的既有实现均无需任何修改。其余三个方案硬编码了 MTU 大小，因此需要一个小补丁来调整 MTU，以兼容我们的网络测量插桩机制（详见下文第 3.1.2 节）。

以 WebRTC 为例，我们说明 Pantheon 的封装脚本如何将其包装为全速流接口。Pantheon 测试的是 Chromium 的 WebRTC 媒体传输实现 [4]，用于拉取并播放一段视频文件。封装脚本在虚拟 X 帧缓冲区（virtual X frame buffer）内分别启动发送端和接收端的 Chromium 进程，并提供一个信令服务器来协调初始连接。整个封装大约包含 200 行 JavaScript 代码。

Pantheon 在设计上易于扩展：研究者只需提交一个拉取请求（pull request），添加指向其算法实现的子模块引用及相应的封装脚本，即可接入新方案。Pantheon 使用持续集成（CI）系统来验证每个提交的方案都能在模拟环境中成功构建并运行。

#### 3.1.2 网络路径测量插桩 {#instrumenting-network-paths}

对于传输方案发送的每一个 IP 数据报，Pantheon 的插桩机制都会追踪其大小、发送时间以及（若成功送达）接收时间。Pantheon 允许任意一端（发送端或接收端）发起连接——即使其中一端位于 NAT 之后——并且阻止传输方案与发送端和接收端之外的节点通信。为实现这一点，Pantheon 在两端之间建立一条虚拟专用网（VPN），称为 **Pantheon-tunnel**，并让所有实验流量都经由该 VPN 传输。

Pantheon-tunnel 由两端各自控制一个虚拟网络设备（TUN）[39] 的软件构成。该软件捕获发往本地 TUN 设备的所有 IP 数据报，为每个数据报分配一个唯一标识符（UID），并记录该 UID 及时间戳。随后，它将数据包及其 UID 封装在一个 UDP 数据报中，通过待测路径发往另一端。接收端解封装后，记录该 UID 和到达时间，并将原始数据包递交给自己的 Pantheon-tunnel TUN 设备。

这种设计有两个主要优势。第一，UID 使得系统能够无歧义地记录每一个数据包的信息（例如，即使数据包发生重传或携带完全相同的载荷也不受影响）。第二，一旦 Pantheon-tunnel 建立完成，网络两端的任意一方都可以充当被测流的发送端或接收端，即便它位于 NAT 之后（只要另一端拥有可路由的 IP 地址以建立隧道即可）。

Pantheon-tunnel 也存在一定缺点。首先，封装会带来 36 字节的开销（用于 UID 和报头），从而相对于待测路径减小了虚拟接口的 MTU；对于假设固定 MTU 的方案，Pantheon 会对其进行相应修补。其次，由于两端各自记录时间戳以测量每个数据报的发送和接收时刻，精确计时要求两端时钟保持同步；两端节点使用 NTP [29] 来实现同步。最后，Pantheon-tunnel 使所有流量在网络层面上都表现为 UDP，因此无法测量网络基于 IP 协议类型进行差别对待的影响。[^2]

**Pantheon-tunnel 的评估。**为验证 Pantheon-tunnel 不会实质性地改变传输协议的性能，我们开展了一项校准实验，测量该隧道对三种 TCP 方案（Cubic、Vegas 和 BBR）性能的影响。我们在印度一处托管机房与 AWS EC2 印度数据中心之间，分别在隧道内和隧道外将每种方案各运行 50 次，每次持续 30 秒，测量每次运行的平均吞吐量和逐包第 95 百分位单向延迟。[^3] 我们对每组统计量（每种方案在隧道内与隧道外各 50 次运行的吞吐量和延迟）执行了双样本 Kolmogorov-Smirnov 检验。没有任何检验在 <i>p</i> &lt; 0.2 的水平下发现统计显著差异。

#### 3.1.3 部署在多样化网络上的节点测试床 {#testbed-of-nodes}

我们在全球多个国家部署了观测节点，包括位于斯坦福（美国）、瓜达拉哈拉（墨西哥）、圣保罗（巴西）、波哥大（哥伦比亚）、新德里（印度）和北京（中国）的蜂窝网络（LTE/UMTS）节点，上述所有地点加上伦敦（英国）、爱荷华（美国）、东京（日本）和悉尼（澳大利亚）的有线网络节点，以及位于尼泊尔的一个 Wi-Fi 网状网络（mesh network）节点。这些节点分别由商业托管机房（墨西哥、巴西、哥伦比亚、印度）、志愿者（中国和尼泊尔）以及 Google Compute Engine（英国、美国、东京、悉尼）提供。

我们发现，雇用商业托管运营商在遥远地区维护 LTE 服务是一种既经济又务实的做法；该公司负责各地本地蜂窝服务的维护、排障和话费充值，而这对高校研究团队来说原本几乎难以做到。不过，这种方式也使我们受限于可用的托管站点以及志愿者提供的节点。目前我们正在沙特阿拉伯上线一个带蜂窝连接的志愿者节点，并欢迎社区提供更多节点支持。

### 3.2 运行机制与测试方法 {#operation-and-testing-methods}

Pantheon 定期在每条路径上对其内置的一系列拥塞控制方案进行基准测试，从而构建起真实世界网络观测档案库。在每条路径上，Pantheon 每周运行多次基准测试。每次测试遵循软件定义的脚本化工作负载（例如，单条流持续 30 秒；或多条交叉流量流按错开的时间依次到达和离开）。对于每次基准测试，Pantheon 会随机确定各拥塞控制方案的执行顺序，然后以轮询（round-robin）方式依次测试每个方案，不断重复直至每个方案都被测试 10 次（对于包含蜂窝链路的无线路径则为 3 次）。这一方法延续了先前学术研究的评估范式 [12, 42, 43]。

在实验过程中，路径两端会反复测量各自相对于同一台公共 NTP 服务器的时钟偏差，并据此计算每个数据包的校正单向延迟。实验结束后，节点会计算汇总统计指标（例如每种方案的平均吞吐量、丢包率和第 95 百分位单向延迟），并将日志（包括数据包轨迹、分析报告和图表）上传至 AWS S3 和 Pantheon 网站（`https://pantheon.stanford.edu`）。

## 4 实验发现 {#findings}

Pantheon 在超过一年的时间里收集并公开发布了十余种传输协议的测量数据。本节对这些数据中的若干关键发现进行高层次综述，重点探讨它们对研究工作和实验方法论的启示。我们关注的是协议之间的相对性能对比，而非单个协议的细微行为，因为对比分析能直接揭示终端主机在特定场景下应当选用何种协议。

为了使我们的发现立足于具体数据实例，我们选取了一条特定路径作为切入点：AWS 巴西到哥伦比亚。该路径代表了位于哥伦比亚的设备从部署在 AWS 上的、合理进行了地理复制（geo-replicated）的应用下载数据时所经历的性能（巴西是距离最近的 AWS 站点）。

**发现 1：表现最佳的协议因路径而异。**图 2a 展示了从 AWS 巴西到哥伦比亚一台使用当地运营商（Claro）LTE 调制解调器的服务器之间，12 种传输协议的吞吐量与延迟表现。[^4] 图 2b 展示了同一组协议从斯坦福大学一台配备 T-Mobile LTE 调制解调器的节点到 AWS 加州节点的吞吐量与延迟。可以观察到显著的性能差异：在巴西-哥伦比亚路径上，PCC 的吞吐量达到了观测最优值（QUIC）的 80% 以内，但其延迟却是最低延迟（SCReAM）的 20 倍；相反，在斯坦福-加州路径上，PCC 的吞吐量仅为观测最优值（Cubic）的 52%，却拥有最低的延迟。由本文一位作者参与开发的 Sprout 方案原本专为美国蜂窝网络设计，在该场景下表现良好（图 2b），但在其他路径上却表现欠佳。

这种差异并非仅仅源于长途路径或地理距离。图 2c 展示了从 AWS 巴西到哥伦比亚一台有线设备的传输协议性能，结果截然不同：各协议的延迟不再相差几个数量级，最大差异不超过 32%；与此同时，某些协议呈现出严格占优（strictly better）——QUIC（Cubic）和（TCP）Cubic 在吞吐量更高、延迟更低两个维度上均优于 BBR 和 Verus。

差异也不仅限于包含蜂窝链路的路径。图 2e 展示了斯坦福与 AWS 加州之间通过高带宽有线链路的性能表现，图 2f 则展示了 Google 东京数据中心与悉尼数据中心之间的性能表现。虽然在两种情况下 PCC 都表现出高吞吐量和高延迟，但在 AWS 场景中 BBR 的吞吐量更胜一筹，而在 Google 数据中心之间 BBR 的吞吐量却低了 34%。此外，LEDBAT 在 AWS 路径上表现尚可，但在 Google 数据中心之间吞吐量极低。

这表明，仅在少量（最坏情况下仅一条）路径上评估性能，可能会得出具有误导性的乐观结论，因为这些结果无法泛化到广泛的网络路径上。

**发现 2：表现最佳的协议因路径方向而异。**图 2d 展示了相反方向路径的性能——即从哥伦比亚同一台蜂窝连接设备发往 AWS 巴西。这一配置刻画了上传照片或通过中继节点直播视频流时的实际性能表现。

在巴西到哥伦比亚方向上，QUIC 严格占优于 Vegas，同时提供更高的吞吐量和更低的延迟。然而在相反方向上，二者的权衡关系变得不再一边倒：Vegas 吞吐量略低，但延迟大幅降低（下降了 9 倍）。类似地，在巴西到哥伦比亚方向上，WebRTC 的吞吐量约为 LEDBAT 的一半，延迟也减半；而在哥伦比亚到巴西方向上，WebRTC 变得严格更差，吞吐量仅为 LEDBAT 的三分之一，延迟却高达四倍。

这说明对网络传输协议的评估必须明确测量路径的两个方向。从积极的一面来看，在检验结果是否具备泛化能力时，同一条路径的两个方向恰好可以提供两组截然不同的网络条件。

**发现 3：协议性能随时间变化，而受竞争流数量的影响相对较小。**图 2g 展示了巴西-哥伦比亚路径相隔两天的两次测量结果（第一次测量用空心圆点表示，与图 2a 相同）。大多数协议在第二次测量中性能明显退化，表现为更低的吞吐量和更高的延迟。原本泾渭分明的 Cubic 和 PCC 在第二次测量中收敛到了几乎相同的性能。更有趣的是，Vegas 的吞吐量下降了 23%，但延迟却降低了一半以上。

<figure markdown>
  ![不同网络路径、流数、时间、方向和地理位置下的协议性能变化](../assets/pantheon-congestion-control-training-ground/fig2-path-variation.png){ loading=lazy }
  <figcaption><strong>图 2：</strong>与图 2a 相比，传输方案的性能随网络路径类型（图 2c）、流数量（图 2h）、时间（图 2g）、数据流方向（图 2d）以及地理位置（图 2b）发生显著变化。图 2e 和图 2f 表明，这种变化并不局限于蜂窝路径。每个方案圆点周围的阴影椭圆表示多次运行间的 1-<i>σ</i> 波动范围。给定测量编号（如 P123），完整结果可在 <code>https://pantheon.stanford.edu/result/123/</code> 查阅。</figcaption>
</figure>

最后，图 2h 展示了巴西-哥伦比亚路径上 3 条流相互竞争时的性能。与图 2a 不同，此时 PCC 和 Cubic 占优于 Vegas，且许多协议在保持相似吞吐量的同时经历了大幅增加的延迟（可能源于路径上更高的队列占用率）。

这说明，对网络传输协议的评估不仅需要覆盖多样化的路径，还需要在时间维度上分散测量。此外，如果重新测量了某一个协议，就必须同时重新测量所有对比协议以确保公平比较，因为网络条件可能已经发生变化。交叉流量（竞争流）是一个重要考量，但从经验数据来看，它对各协议相对性能的影响较为温和。不过我们确实发现，大幅偏离传统拥塞控制机制的方案（如 PCC）在某些场景下表现出较差的公平性：在东京与悉尼之间的一组实验（P1442）中，我们观测到三条 PCC 流的吞吐量之比竟达到 32:4:1。这一现象似乎与 PCC 原论文中的公平性结论相矛盾，进一步凸显了在多样化路径上建设共享评估平台的必要性。

## 5 校准网络模拟器 {#calibrated-emulators}

第 4 节的结果表明，传输协议的性能随众多特征（包括时间）剧烈波动。这给协议研发以及研究者复现彼此结果带来了巨大挑战。一种历史悠久的做法是以牺牲部分真实性为代价，在仿真或模拟环境 [14] 中而非真实公网中测量协议，以获得可控、可复现的结果——常用工具包括 Dummynet [6, 33]、NetEm [20]、Mininet [19] 和 Mahimahi [27]。

这些工具各自提供了大量参数和机制以重现不同的网络行为，而且计算机网络领域存在一种传统观念：模拟器越精细、细节越丰富，效果就越好。然而，如何选取参数值来忠实模拟某条特定目标网络，依然是一个开放问题。

本文为网络模拟器提出了一种全新的评价指标：即在包含端主机算法的完整系统中，用模拟器替代真实网络路径而不改变系统整体性能的程度。具体而言，我们将**模拟器的准确性**定义为：一组参考传输算法在模拟器上运行所得的吞吐量与延迟统计量，与它们在目标真实网络路径上运行所得对应统计量之间的平均差异。参与测试的传输算法集合越广泛、越多样，对模拟器准确性的刻画就越充分：每一种新算法都如同一个新的探针，可能将网络推入边界情况或异常状态，从而充分检验模拟器并暴露模型失配之处。

与某些传统认知不同，我们并不认为越精细的网络模型就一定越好。我们认为这是一个经验性问题：参数过多的网络模型会带来过拟合（overfitting）的风险——只有当参数更少的模型无法达到足够精度时，引入更多参数才是合理的。

### 5.1 模拟器特征 {#emulator-characteristics}

我们发现，一个五参数网络模型便足以生成能够近似多种真实路径的模拟器，使一系列算法的吞吐量与延迟平均匹配误差控制在 17% 以内。借助这些经过校准的模拟器，研究者可以在模拟环境中并行测试实验性的新方案——必要时甚至可以同时运行数千个变体——并且所得结果有很大把握能够预测它们未来的真实世界表现。[^5]

这五个参数分别是：

1. 瓶颈链路速率（bottleneck link rate）；
2. 恒定传播延迟（constant propagation delay）；
3. 发送端队列的队尾丢弃（DropTail）阈值；
4. 随机丢包率（逐包独立同分布，i.i.d.）；
5. 一个二进制标志位，用于选择链路是**等时运行**（isochronous，所有数据包到达间隔相等），还是由**无记忆泊松点过程**（memoryless Poisson point process）控制数据包交付——后者是一些 LTE 网络所观测到的典型行为特征 [42]。

为了基于上述参数构建模拟器，Pantheon 采用了基于容器的 Mahimahi 网络模拟器 [27]。简言之，Mahimahi 在单台宿主机上为发送端和接收端各自提供隔离的 Linux 网络命名空间（即容器）。一个模拟器由一系列嵌套组件串联而成，每个组件负责建模一种特定的网络效应：例如，`mm-loss` 容器以指定概率在出向或入向随机丢弃数据包。

### 5.2 自动校准模拟器以匹配真实网络路径 {#automatically-calibrating-emulators}

给定某条特定网络路径上的一组实测结果，Pantheon 能够通过下文所述的自动参数搜索流程，在大约两小时内生成一个复现相同结果的模拟器。

为寻找合适的模拟器参数组合，Pantheon 使用非线性优化流程在参数空间中进行搜索，目标是找到向量 <i>x</i> 的最优值，其中 <i>x</i> 表示模拟器的 `<速率, 传播延迟, 队列大小, 丢包率>`。[^6]

优化过程为每组模拟器参数计算一个**复现误差**（replication error）<i>f</i>(<i>x</i>)，其定义为：在所有参考传输算法上，真实与模拟平均吞吐量之间的百分比变化，以及真实与模拟平均第 95 百分位延迟之间的百分比变化的平均值。为了最小化 <i>f</i>(<i>x</i>)，必须采用非线性优化，因为 <i>f</i>(<i>x</i>) 既没有解析数学表达式，也无法求导。此外，无论在模拟路径还是真实网络路径上，<i>f</i>(<i>x</i>) 都具有非确定性和噪声。

Pantheon 采用**贝叶斯优化**（Bayesian optimization）[25]——这是一种标准方法，专门用于在观测代价高昂且无法获得导数的情况下优化带噪声函数的输出。[^7] 该方法首先假设目标函数 <i>f</i>(<i>x</i>) 采样自一个宽泛的先验分布（高斯过程是标准选择，也是我们所采用的）。每一次采样（即计算给定参数 <i>x</i> 下的模拟器复现误差）都会更新 <i>f</i>(<i>x</i>) 的后验分布。随后，贝叶斯优化利用采集函数（acquisition function）引导算法在输入空间中搜索下一个候选点 <i>x</i>。我们使用了 Spearmint [38] 贝叶斯优化工具包，它采用“期望改进”（expected improvement）作为采集函数，旨在最大化相对于当前最优值的期望提升 [25]。

### 5.3 模拟结果 {#emulation-results}

我们为 Pantheon 的六条路径训练了模拟器，每条路径在 30 台 4 vCPU 的 EC2 机器上大约耗时 2 小时。图 3 展示了两条代表性网络路径（尼泊尔的无线设备和墨西哥的有线设备）上各方案的校准结果。实心圆点代表各方案在真实网络路径上的实测平均性能，空心圆点代表在对应校准模拟器上的性能。两个圆点越接近，说明模拟器对该方案性能的复现越准确。

<figure markdown>
  ![校准模拟器在无线与有线路径上的逐方案复现误差示例](../assets/pantheon-congestion-control-training-ground/fig3-calibrated-emulators.png){ loading=lazy }
  <figcaption><strong>图 3：</strong>校准模拟器逐方案误差示例。实心圆点表示各网络路径上的真实测量结果；空心圆点表示在最佳复现所有结果的模拟器上的对应结果。全有线路径模拟器的保真度高于部分无线路径模拟器（第 5.3 节）。</figcaption>
</figure>

| 路径 | 误差（%） |
| --- | ---: |
| 尼泊尔至 AWS 印度（Wi-Fi，1 条流，P188） | 19.1 |
| AWS 巴西至哥伦比亚（蜂窝，1 条流，P339） | 13.0 |
| 墨西哥至 AWS 加州（蜂窝，1 条流，P196） | 25.1 |
| AWS 韩国至中国（有线，1 条流，P361） | 17.7 |
| 印度至 AWS 印度（有线，1 条流，P251） | 15.6 |
| AWS 加州至墨西哥（有线，1 条流，P353） | 12.7 |
| AWS 加州至墨西哥（有线，3 条流，P1237） | 14.4 |

*图 4：校准模拟器在六条单流路径和一条包含三条错开交叉流量流的路径上的复现误差。*

| 路径 | 特征变更 | 误差（%） |
| --- | --- | ---: |
| 中国有线 | 仅链路速率 | 211.8 |
| 中国有线 | 增加传播延迟 | 211.8 → 189.7 |
| 中国有线 | 增加缓冲区大小 | 189.7 → 32.3 |
| 中国有线 | 增加随机丢包 | 32.3 → 17.7 |
| 哥伦比亚蜂窝 | 恒定速率 → 泊松过程 | 23.7 → 13.0 |

*图 5：模拟器的五个参数各自都有助于降低复现误差。对于中国有线路径，我们从单个参数起步，按贡献大小依次加入其余三个特征。哥伦比亚蜂窝路径则需要抖动（泊松交付过程）才能达到良好精度。*

我们观察到，模拟器大致保留了各方案在每条路径上平均性能的相对排序。图 4 列出了各校准模拟器复现 Pantheon 所有拥塞控制方案吞吐量和延迟性能的平均误差。为确认每个参数的必要性，我们在复现中国有线设备路径时，从仅含恒定速率的基础模拟器出发，逐步测量增加延迟、队列大小和丢包参数带来的收益；对于蜂窝设备路径，我们则测量了采用泊松链路速率替代恒定速率带来的收益。如图 5 所示，每增加一个参数都提升了模拟器的保真度。

Pantheon 内置了多个校准模拟器，定期在每个模拟器上以单流和多流场景运行所有传输算法，并将结果发布到公开档案库中。研究者也可以在本地运行这些校准模拟器。

此外，Pantheon 还包含并定期评估一组由 Google 同仁建议的“病态”（pathological）模拟器。它们模拟了在部署 BBR 方案过程中遇到的极端网络行为：极小的缓冲区容量、严重的 ACK 聚合（ACK aggregation）以及令牌桶流量管制器（token-bucket policers）。

总体而言，我们的目标是让 Pantheon 拥有足够丰富且特性清晰的模拟器库，使研究者能够在模拟环境中（或许一次并行测试数千个变体）取得实质性进展——并期望当方案部署到真实互联网上进行评估时，意外情况能大幅减少。

## 6 Pantheon 应用案例 {#pantheon-use-cases}

我们将 Pantheon 构想为一个公共评估平台以及研发新型传输协议和拥塞控制方案的得力助手。本节介绍 Pantheon 发挥价值的三种不同方式：前两种来自其他研究团队借助 Pantheon 推进工作的实际经验；第三种则是一个激进的数据驱动拥塞控制设计实例，基于直接从 Pantheon 网络模拟器中学习得到的神经网络。

**案例 1：Vivace——在真实世界中验证新方案。**Dong 等人 [13] 提出了名为 Vivace 的新型拥塞控制方案，它是 PCC [12] 的继任者。他们向 Pantheon 贡献了该方案的三个变体，通过检视 Pantheon 在一系列真实世界路径上采集的数据包轨迹以及 Vivace 与其他方案的对比分析，来评估和调优 Vivace 的性能。这与 Pantheon 成为研究社区公共资源的目标（第 1 节）高度契合。

**案例 2：Copa——结合实测开展迭代设计。**Arun 和 Balakrishnan [2] 提出了另一项新方案 Copa，它通过调整拥塞窗口和发送速率来优化一个目标函数。与 Vivace 主要作为成型设计部署到 Pantheon 上不同，Copa 将 Pantheon 深度融入了设计流程之中：作者先后部署了六个原型版本，利用 Pantheon 的测量结果指导每一次迭代。这展示了 Pantheon 的另一种用法——自动在真实互联网上部署并测试原型，并收集真实运行环境下的（in vivo）性能数据。

**案例 3：Indigo——从数据中提炼算法。**作为数据驱动设计的极致案例，我们提出 Indigo——一种机器学习拥塞控制方案，其设计直接从 Pantheon 收集的数据中提取而来。

使用机器学习为真实世界训练拥塞控制方案极具挑战性。主要原因在于直接从真实互联网学习是不切实际的：机器学习算法通常需要数千次迭代以及数小时至数周的训练时间，而正如第 4 节所示，真实路径随时间演化的速度远远快于学习算法的收敛速度。Pantheon 的校准模拟器（第 5 节）提供了一条替代途径：它们具备可复现性、可以大规模并行实例化，并且专为复现拥塞控制方案的行为而设计。因此，我们的高层策略是利用模拟器训练 Indigo，然后通过 Pantheon 在真实世界中进行评估。

Indigo 代表了我们相信由 Pantheon 所催生的一类全新数据驱动算法。具体而言，Pantheon 通过提供公共基准、持续演进的数据集以及经过校准的模拟器，支持了近似真实的离线训练与测试。下面我们简要介绍 Indigo 的设计，更详尽的阐述留待未来工作。

**Indigo 概述。**从核心来看，Indigo 只做两件事：观测网络状态，并调整其拥塞窗口（即允许在途的数据包数量）。每当收到一个 ACK 时进行一次观测，用于更新下文定义的 Indigo 内部状态；Indigo 每 10 ms 调整一次拥塞窗口。其状态向量包含：

1. 排队延迟的指数加权移动平均（EWMA），以当前 RTT 与本次连接期间观测到的最小 RTT 之差来度量；
2. 发送速率的 EWMA，定义为自上一个被确认数据包发出以来发送的字节数除以 RTT；
3. 接收速率的 EWMA，定义为自最近被确认数据包发送前的那个 ACK 以来接收到的字节数除以对应时间间隔（其思路类似于并受启发于 TCP BBR 的交付速率 [7]）；
4. 当前拥塞窗口大小；
5. 上一次采取的动作。

Indigo 使用一个包含 1 层、32 个隐藏单元的长短期记忆（LSTM）循环神经网络 [21] 来存储从状态到动作的映射（该超参数是在 Pantheon 上经过大量评估后选定的）。Indigo 需要一个训练阶段（见下文），粗略地说，在训练阶段中它学习状态到动作的映射；一旦训练完成并投入部署，该映射便保持固定。

需要指出的是，隐藏单元数量、动作空间、状态内容等可能还存在更优的参数选择。我们发现上述配置已经能够取得良好性能，进一步的改进留待未来工作。作为对参数选择的初步验证，我们在模拟网络上训练并测试了隐藏单元数从 1 到 256 不等的多个 Indigo 版本，结果表明 16 到 128 之间的取值均能取得良好性能。

<figure markdown>
  ![Indigo 在真实有线路径单流场景下的性能表现](../assets/pantheon-congestion-control-training-ground/fig6-indigo-single-flow.png){ loading=lazy }
  <figcaption><strong>图 6：</strong>真实有线路径，单流场景。Indigo 的性能位于吞吐量-延迟权衡前沿。未使用校准模拟器训练的 Indigo（“Indigo w/o calib”）性能较差。</figcaption>
</figure>

<figure markdown>
  ![Indigo 在真实有线路径多流场景下的性能表现与带宽公平共享](../assets/pantheon-congestion-control-training-ground/fig7-indigo-multi-flow.png){ loading=lazy }
  <figcaption><strong>图 7：</strong>真实有线路径，多流场景。图 7a 展示了所有拥塞控制方案在多流场景下的性能；图 7b 展示了图 7a 中一次三流测试（各流间隔 10 秒启动）的吞吐量随时间变化曲线，可见 Indigo 能够公平地共享带宽。</figcaption>
</figure>

**Indigo 的训练阶段。**Indigo 采用模仿学习（imitation learning）[3, 34] 来训练其神经网络。从高层来看，这一过程分为两步：首先，针对 Indigo 要训练的每条链路，生成一个或多个**拥塞控制神谕**（congestion-control oracles）——即能够将状态完美映射到正确动作的理想化算法；然后，应用标准的模仿学习算法，利用这些神谕生成训练数据。

当然，真实世界路径并不存在神谕。因此，我们转而为模拟路径生成神谕；这之所以可行，正是因为 Pantheon 的模拟器（第 5 节）仅有少量参数。根据神谕的定义，如果我们知道了某条链路的理想拥塞窗口，就拥有了该链路的神谕：对于任意状态，输出能够使拥塞窗口最接近理想值的动作即可。

一个关键洞见在于，对于模拟链路，我们可以非常精确地近似出理想拥塞窗口。对于带宽恒定、最小单向延迟恒定的简单链路，理想窗口即为每条流的带宽延迟积（BDP）。对于校准模拟器（包含 DropTail 队列、丢包等特性），我们先计算出 BDP，然后在该值附近于模拟环境中搜索最优的固定拥塞窗口大小。

在为每条训练链路生成拥塞控制神谕之后，我们使用最先进的模仿学习算法 DAgger [34] 来训练神经网络。对于每条训练链路，DAgger 按如下步骤训练 Indigo 的神经网络：首先，让神经网络在该训练链路的模拟器上执行一系列拥塞控制决策，并记录触发每次决策的状态向量；接着，利用拥塞控制神谕为每个记录下来的状态向量标注正确动作；最后，将得到的状态-动作映射作为训练数据更新神经网络。上述过程不断重复，直至进一步训练不再改变神经网络为止。

**Indigo 的性能表现。**下面我们将 Indigo 的性能与其他拥塞控制方案进行对比，并评估 Pantheon 校准模拟器相对于仅在固定带宽、固定延迟模拟器上训练所带来的收益。

我们在 24 个与 Pantheon 真实网络路径无关的合成模拟器以及校准模拟器（第 5 节）上训练了 Indigo。这些合成模拟器由（5、10、20、50、100、200 Mbps）六种链路速率与（10、20、40、80 ms）四种最小单向延迟两两组合而成，均配置无限缓冲区且无丢包。

**Indigo 在 Pantheon 上的表现。**我们发现 Indigo 一贯地取得了良好性能。图 6 对比了 Indigo 与其他方案在两条有线路径单流场景下的表现：在两条路径上，Indigo 均位于吞吐量-延迟权衡前沿（tradeoff frontier）。图 7 展示了 Indigo 在多流场景下的性能：图 7a 展示了 Pantheon 所有拥塞控制方案在印度至 AWS 印度有线路径上的表现，Indigo 再次处于吞吐量-延迟权衡前沿；图 7b 是图 7a 中某次测试的时域曲线图，表明 Indigo 至少在部分场景下能够实现公平的带宽共享。

**校准模拟器的收益。**图 6 和图 7 还展示了一个 Indigo 变体——“Indigo w/o calib”，它仅在合成模拟器上训练，而未使用校准模拟器。可以看到，在校准模拟器上训练的版本始终至少同样好或更优。

## 7 讨论、局限性与未来工作 {#discussion-limitations-and-future-work}

**改进 Pantheon。**如果能够收集到更多关于拥塞控制方案的数据，Pantheon 将会更具价值。例如，Pantheon 目前仅从少数节点收集数据——与大型运营商哪怕仅在十亿级用户群体的一小部分上就能开展的评估相比，规模仍然小得多。

此外，地理位置的邻近并不能保证网络路径的相似性：同一座城市中的两个节点可能拥有截然不同的网络连接。Pantheon 目前也仅在全速（full throttle）模式下测试拥塞控制方案；引入其他流量模式（例如类 Web 工作负载）可能会为研究者提供宝贵信息（例如，方案如何影响网页加载时间）。

最后，Pantheon 目前仅测量同一方案下多条交叉流量流之间的相互作用，但我们正在扩展系统以支持测量不同方案之间的交互。这类测量将有助于评估真实世界中的公平性。

**改进校准模拟器。**我们当前的模拟器在复现吞吐量和延迟指标时的平均误差约为 17%。一个开放问题是：我们能否在不引入过拟合风险的前提下进一步提升模拟器的保真度——尤其是在蜂窝路径上？在优化目标中纳入第 95 百分位延迟和平均吞吐量之外的其他指标，或许是一条可行路径。向 Pantheon 添加更多传输方案也可能有所帮助——或者可能会揭示出我们通过经验确定的当前参数集合对某些方案而言尚不充分。

**Indigo。**我们以 Indigo 为案例展示了一种高度依赖 Pantheon 模拟器族的数据驱动拥塞控制设计方法。Indigo 训练出的模型结构复杂，可能存在未知的失效模式，但迄今为止的实验结果已经证明了 Pantheon 能够为协议设计开辟全新范式。

## 8 结论 {#conclusion}

Pantheon 集成了多种传输协议以及用于评估和开发这些协议的分布式测量节点与网络模拟器系统。通过在多样化路径上持续测量众多传输协议和拥塞控制算法，Pantheon 为研究和改进它们的性能提供了一个“训练场”。此外，通过生成匹配真实路径的校准模拟器，Pantheon 使研究者能够以可复现且准确的方式评估协议。

Pantheon 已经助力了两项近期发表的拥塞控制算法 [2, 13] 的研发，并支撑了我们自身的数据驱动协议设计探索。在计算机科学的其他领域，社区基准测试和周期性同台竞技极大地推动了技术进步，并激励研究者在彼此工作的基础上不断前行：例如计算机视觉领域的 ImageNet、数据处理领域的 TPC 系列与 Sort Benchmarks、机器学习领域的 Kaggle 竞赛等。我们期望，随着时间推移，Pantheon 也能在计算机网络领域发挥类似的作用。

## 致谢 {#acknowledgements}

我们感谢 USENIX ATC 审稿人提供的宝贵意见和建议。我们感谢 Yuchung Cheng、Janardhan Iyengar、Michael Schapira 和 Hari Balakrishnan 在整个项目期间给予的反馈。本研究得到了 NSF 基金 CNS-1528197、DARPA 基金 HR0011-15-2-0047、Intel/NSF 基金 CPS-Security-1505728、安全物联网项目（Secure Internet of Things Project），以及华为、VMware、Google、Dropbox、Facebook 和斯坦福平台实验室（Stanford Platform Lab）的资助。

## 参考文献 {#references}

- [1] ALIZADEH, M., GREENBERG, A., MALTZ, D. A., PADHYE, J., PATEL, P., PRABHAKAR, B., SENGUPTA, S., AND SRIDHARAN, M. Data center TCP (DCTCP). In *ACM SIGCOMM Computer Communication Review* (2010), vol. 40, ACM, pp. 63–74.
- [2] ARUN, V., AND BALAKRISHNAN, H. Copa: Practical delay-based congestion control for the internet. In *15th USENIX Symposium on Networked Systems Design and Implementation (NSDI)* (2018), USENIX Association.
- [3] BENGIO, S., VINYALS, O., JAITLY, N., AND SHAZEER, N. Scheduled sampling for sequence prediction with recurrent neural networks. *CoRR* abs/1506.03099 (2015).
- [4] BERGKVIST, A., BURNETT, D. C., JENNINGS, C., NARAYANAN, A., AND ABOBA, B. WebRTC 1.0: Real-time communication between browsers. Working draft, W3C 91 (2012).
- [5] BRAKMO, L. S., O'MALLEY, S. W., AND PETERSON, L. L. TCP Vegas: New Techniques for Congestion Detection and Avoidance. In *SIGCOMM* (1994).
- [6] CARBONE, M., AND RIZZO, L. Dummynet revisited. *SIGCOMM Comput. Commun. Rev.* 40, 2 (Apr. 2010), 12–20.
- [7] CARDWELL, N., CHENG, Y., GUNN, C. S., YEGANEH, S. H., AND JACOBSON, V. BBR: Congestion-based congestion control. *Queue* 14, 5 (2016), 50.
- [8] CHEN, J., SUBRAMANIAN, L., IYENGAR, J., AND FORD, B. TAQ: Enhancing fairness and performance predictability in small packet regimes. In *Proceedings of the Ninth European Conference on Computer Systems* (New York, NY, USA, 2014), EuroSys '14, ACM, pp. 7:1–7:14.
- [9] CHENG, Y., AND CARDWELL, N. Making Linux TCP fast.
- [10] CHUN, B., CULLER, D., ROSCOE, T., BAVIER, A., PETERSON, L., WAWRZONIAK, M., AND BOWMAN, M. PlanetLab: An Overlay Testbed for Broad-Coverage Services. *ACM SIGCOMM Computer Communication Review* 33, 3 (July 2003), 00–00.
- [11] DENG, J., DONG, W., SOCHER, R., LI, L.-J., LI, K., AND FEI-FEI, L. ImageNet: A large-scale hierarchical image database. In *Computer Vision and Pattern Recognition, 2009. CVPR 2009. IEEE Conference on* (2009), IEEE, pp. 248–255.
- [12] DONG, M., LI, Q., ZARCHY, D., GODFREY, P. B., AND SCHAPIRA, M. PCC: Re-architecting congestion control for consistent high performance. In *Presented as part of the 12th USENIX Symposium on Networked Systems Design and Implementation (NSDI)* (2015).
- [13] DONG, M., MENG, T., ZARCHY, D., ARSLAN, E., GILAD, Y., GODFREY, B., AND SCHAPIRA, M. PCC Vivace: Online-learning congestion control. In *15th USENIX Symposium on Networked Systems Design and Implementation (NSDI)* (2018), USENIX Association.
- [14] FALL, K., AND FLOYD, S. Simulation-based comparisons of Tahoe, Reno and SACK TCP. *SIGCOMM Comput. Commun. Rev.* 26, 3 (July 1996), 5–21.
- [15] FLOYD, S., AND KOHLER, E. Internet research needs better models. *SIGCOMM Comput. Commun. Rev.* 33, 1 (Jan. 2003), 29–34.
- [16] FLOYD, S., AND PAXSON, V. Difficulties in simulating the internet. *IEEE/ACM Trans. Netw.* 9, 4 (Aug. 2001), 392–403.
- [17] GERSHGORN, D. The data that transformed AI research—and possibly the world. *Quartz*, `https://qz.com/1034972/the-data-that-changed-the-direction-of-ai-research-and-possibly-the-world`, July 2017.
- [18] HA, S., RHEE, I., AND XU, L. CUBIC: A new TCP-friendly high-speed TCP variant. *SIGOPS Oper. Syst. Rev.* 42, 5 (July 2008), 64–74.
- [19] HANDIGOL, N., HELLER, B., JEYAKUMAR, V., LANTZ, B., AND MCKEOWN, N. Reproducible network experiments using container-based emulation. In *Proceedings of the 8th International Conference on Emerging Networking Experiments and Technologies* (New York, NY, USA, 2012), CoNEXT '12, ACM, pp. 253–264.
- [20] HEMMINGER, S. Network emulation with NetEm. In *Linux conf au* (2005), pp. 18–23.
- [21] HOCHREITER, S., AND SCHMIDHUBER, J. Long short-term memory. *Neural Computation* 9, 8 (1997), 1735–1780.
- [22] JACOBSON, V. Congestion avoidance and control. In *Symposium Proceedings on Communications Architectures and Protocols* (New York, NY, USA, 1988), SIGCOMM '88, ACM, pp. 314–329.
- [23] JOHANSSON, I., AND SARKER, Z. Self-clocked rate adaptation for multimedia. Tech. Rep. RFC8298, Internet Engineering Task Force, 2017.
- [24] LANGLEY, A., RIDDOCH, A., WILK, A., VICENTE, A., KRASIC, C., ZHANG, D., YANG, F., KOURANOV, F., SWETT, I., IYENGAR, J., ET AL. The QUIC transport protocol: Design and Internet-scale deployment. In *Proceedings of the Conference of the ACM Special Interest Group on Data Communication* (2017), ACM, pp. 183–196.
- [25] MOČKUS, J. On Bayesian methods for seeking the extremum. In *Optimization Techniques IFIP Technical Conference* (1975), Springer, pp. 400–404.
- [26] Netflix Open Connect. `https://openconnect.netflix.com/`.
- [27] NETRAVALI, R., SIVARAMAN, A., DAS, S., GOYAL, A., WINSTEIN, K., MICKENS, J., AND BALAKRISHNAN, H. Mahimahi: Accurate record-and-replay for HTTP. In *Proceedings of the 2015 USENIX Conference on USENIX Annual Technical Conference* (Berkeley, CA, USA, 2015), USENIX ATC '15, USENIX Association, pp. 417–429.
- [28] The network simulator - ns-2. `http://www.isi.edu/nsnam/ns/`.
- [29] NTP: The network time protocol. `http://www.ntp.org/`.
- [30] OTT, M., SESKAR, I., SIRACCUSA, R., AND SINGH, M. ORBIT testbed software architecture: Supporting experiments as a service. In *Proceedings of the First International Conference on Testbeds and Research Infrastructures for the Development of Networks and Communities* (Washington, DC, USA, 2005), TRIDENTCOM '05, IEEE Computer Society, pp. 136–145.
- [31] PAXSON, V., AND FLOYD, S. Why we don't know how to simulate the Internet. In *Proceedings of the 29th Conference on Winter Simulation* (Washington, DC, USA, 1997), WSC '97, IEEE Computer Society, pp. 1037–1044.
- [32] RAMAKRISHNAN, K. K., AND JAIN, R. A binary feedback scheme for congestion avoidance in computer networks. *ACM Trans. on Comp. Sys.* 8, 2 (May 1990), 158–181.
- [33] RIZZO, L. Dummynet: A simple approach to the evaluation of network protocols. *SIGCOMM Comput. Commun. Rev.* 27, 1 (Jan. 1997), 31–41.
- [34] ROSS, S., GORDON, G. J., AND BAGNELL, J. A. No-regret reductions for imitation learning and structured prediction. *CoRR* abs/1011.0686 (2010).
- [35] SCHAPIRA, M., AND WINSTEIN, K. Congestion-control throwdown. In *Proceedings of the 16th ACM Workshop on Hot Topics in Networks* (New York, NY, USA, 2017), HotNets-XVI, ACM, pp. 122–128.
- [36] SHALUNOV, S., HAZEL, G., IYENGAR, J., AND KUEHLEWIND, M. Low extra delay background transport (LEDBAT). Tech. Rep. RFC6817, Internet Engineering Task Force, 2012.
- [37] SIVARAMAN, A., WINSTEIN, K., THAKER, P., AND BALAKRISHNAN, H. An experimental study of the learnability of congestion control. In *Proceedings of the 2014 ACM Conference on SIGCOMM* (New York, NY, USA, 2014), SIGCOMM '14, ACM, pp. 479–490.
- [38] SNOEK, J., LAROCHELLE, H., AND ADAMS, R. P. Practical Bayesian optimization of machine learning algorithms. In *Advances in Neural Information Processing Systems* (2012), pp. 2951–2959.
- [39] Universal TUN/TAP device driver. `https://www.kernel.org/doc/Documentation/networking/tuntap.txt`.
- [40] WHITE, B., LEPREAU, J., AND GURUPRASAD, S. Lowering the barrier to wireless and mobile experimentation. *SIGCOMM Comput. Commun. Rev.* 33, 1 (Jan. 2003), 47–52.
- [41] WINSTEIN, K., AND BALAKRISHNAN, H. TCP ex Machina: Computer-generated congestion control. In *Proceedings of the ACM SIGCOMM 2013 Conference on SIGCOMM* (New York, NY, USA, 2013), SIGCOMM '13, ACM, pp. 123–134.
- [42] WINSTEIN, K., SIVARAMAN, A., AND BALAKRISHNAN, H. Stochastic forecasts achieve high throughput and low delay over cellular networks. In *Presented as part of the 10th USENIX Symposium on Networked Systems Design and Implementation (NSDI)* (2013), USENIX, pp. 459–471.
- [43] ZAKI, Y., PÖTSCH, T., CHEN, J., SUBRAMANIAN, L., AND GÖRG, C. Adaptive congestion control for unpredictable cellular networks. In *Proceedings of the 2015 ACM Conference on Special Interest Group on Data Communication* (New York, NY, USA, 2015), SIGCOMM '15, ACM, pp. 509–522.

## 脚注 {#footnotes}

[^1]: 例如，该接口允许测量多条长连接流的组合（通过定时事件启动和停止某条流），但不允许调用方让某个方案一直运行直至恰好传输完 <i>x</i> 字节。这意味着 Pantheon 无法可靠地测量混合小文件传输的流完成时间（flow-completion time）。

[^2]: Google 在部署 QUIC UDP 协议后的大规模测量 [24] 表明，此类基于协议类型的歧视极为罕见。

[^3]: 对于在隧道外运行的 BBR，我们只能测量其平均吞吐量（而无法测量延迟）。在原生环境下运行时，BBR 的性能依赖于 TCP 分段卸载（TCP segmentation offloading）[9]，若没有隧道封装，便无法精确测量逐包延迟。

[^4]: 本文中的所有结果及支撑原始数据均可在 Pantheon 档案库中找到；例如，标注为 P123 的实验位于 `https://pantheon.stanford.edu/result/123/`。

[^5]: 在一项留一交叉验证（leave-one-out cross-validation）实验中，我们证实：针对 <i>n</i> − 1 种传输算法的性能训练出的模拟器，能够以约 20% 以内的误差准确预测未见过的第 <i>n</i> 种方案的性能（结果未展示）。

[^6]: 该优化会运行两次，以便在恒定速率和泊松交付过程之间择优。

[^7]: 每次评估 <i>f</i>(<i>x</i>) 都需要将 Pantheon 的所有拥塞控制方案在一个脚本化的 30 秒场景中于模拟路径上各运行三次。由于这些运行是并行执行的，每次评估 <i>f</i>(<i>x</i>) 大约消耗 30 秒的挂钟时间（wall-clock time）。
