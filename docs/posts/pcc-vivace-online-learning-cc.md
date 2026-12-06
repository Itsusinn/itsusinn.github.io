---
title: PCC Vivace：基于在线学习的拥塞控制
date: 2026-12-06
slug: pcc-vivace-online-learning-cc
authors:
  - ihsin
categories:
  - 计算机网络
draft: true
---

# PCC Vivace：基于在线学习的拥塞控制

原文发表于 NSDI 2018（15th USENIX Symposium on Networked Systems Design and Implementation, April 9–11, 2018, Renton, WA, USA, pp. 343–356）。本文为中文译文，原文及图表的权利归原权利人所有。

Mo Dong<sup>*</sup>、Tong Meng<sup>*</sup>、Doron Zarchy<sup>†</sup>、Engin Arslan<sup>‡</sup>、Yossi Gilad<sup>§</sup>、P. Brighten Godfrey<sup>*</sup>、Michael Schapira<sup>†</sup>

<sup>*</sup>伊利诺伊大学厄巴纳-香槟分校（UIUC）；<sup>†</sup>耶路撒冷希伯来大学（Hebrew University of Jerusalem）；<sup>‡</sup>内华达大学里诺分校（University of Nevada, Reno）；<sup>§</sup>麻省理工学院（MIT）

TCP 的拥塞控制架构长期受困于糟糕的性能表现。因此，近年来学术界和工业界对新型拥塞控制方法的兴趣激增。然而，我们表明，以往的方法仍未能达到理想性能。我们借鉴机器学习中关于在线（凸）优化的丰富理论成果，在近期提出的 PCC 框架内设计了一种新型速率控制协议——Vivace。我们的理论与实验分析表明，在性能（吞吐量、延迟、丢包）、收敛速度、缓解缓冲区膨胀（bufferbloat）、对动态网络条件的响应能力以及对传统 TCP 的友好性等多个维度上，Vivace 在一系列场景中均显著优于传统 TCP 变体、PCC 框架的先前实现以及 BBR。Vivace 仅需在发送端进行修改，因而易于实际部署。

<!-- more -->

## 1 引言 {#introduction}

近年来，学术界与工业界对改进互联网拥塞控制的兴趣激增 [8, 11, 13, 19, 21, 22, 24, 25, 31, 32, 36]，这充分表明当今主流的拥塞控制算法——TCP 家族——已难以满足关键的性能需求。事实上，传输层速率控制面临着诸多挑战。首先，拥塞控制架构必须能够在多变且复杂的网络条件下高效利用网络资源。这包括同时优化吞吐量、丢包与延迟，并在各种环境中做到这一点——例如存在非拥塞丢包的链路 [8]、高 RTT 的跨洲链路、以及 WiFi 和 LTE 等高度动态的网络。其次，当多个发送端竞争网络资源时，拥塞控制应保证快速收敛到稳定且公平的速率。这一需求对高清视频流或虚拟现实视频流等应用尤为重要。最后，拥塞控制方案应当易于部署且安全可靠（例如对现有协议足够友好）。

传统算法 [6, 15, 23] 未能满足前两项要求；在存在非拥塞丢包的情况下，其性能甚至可能与最优值相差高达 10 倍 [11]。近期的多项研究，包括 Remy [31]、PCC [11] 和 BBR [8]，探索了应对这一挑战的新途径。

Remy 用离线优化方案取代了人工设计，针对预先指定的网络条件范围，在特定的设计空间内搜索最优协议。尽管 Remy 生成的 TCP 能够获得很高的性能，但当实际网络条件偏离输入假设时，其性能在本质上容易出现退化 [27]。BBR 采取白盒网络建模方法，将性能测量值的变化模式（例如交付速率的上升）映射为推测的底层网络状态（例如瓶颈吞吐量和延迟）。PCC 则采取黑盒方法：PCC 发送端观测以特定速率发送所产生的性能指标，将这些指标转化为数值化的效用值（utility value），并朝经验上对应更高效用的方向调整发送速率。我们的实验表明，尽管 [11] 中 PCC 的具体实现（下文称为“PCC Allegro”或简称 Allegro）以及 BBR 的实现 [8] 均较传统方案有显著提升，但它们仍未能实现最优的低延迟，且在收敛速度与稳定性之间的权衡也远非理想。具体而言，BBR 在收敛后表现出较高的速率方差和较高的丢包率，而 PCC Allegro 的收敛时间过长。此外，当 BBR 的网络模型未能反映现实环境的复杂性时，其性能可能严重受损。最后，尽管 BBR 在设计时考虑了 TCP 友好性，但两者在实际中对 TCP 都具有很强的侵略性。

为克服上述局限，我们从在线（凸）优化文献 [12, 16, 37] 中汲取灵感，设计了新型拥塞控制方案 PCC Vivace。Vivace 沿用了 PCC 的高层架构——即效用函数框架与学习型速率控制算法——但以截然不同的方式实现了这两个组件。首先，Vivace 依托于一种以学习理论为指导的新型效用推导框架，将延迟最小化和 TCP 友好性等关键考量纳入其中。其次，Vivace 采用基于梯度上升的、可证明（渐近）最优的在线优化方法，以实现高网络容量利用率、对变化的快速响应以及快速而稳定的收敛。具体而言，我们的贡献如下：

1. **一种原理严谨的传输效用框架，并带来多项新颖推论。**我们证明，对于恰当选择的、不仅包含吞吐量与丢包（如 Allegro 那样）而且纳入延迟的效用函数，稳定的全局速率配置（纳什均衡）总是存在；我们揭示了随机丢包容忍度与多发送端竞争收敛时丢包率之间的权衡；并且支持在具有异构效用函数的竞争发送端之间实现可控的容量分配（这为未来在 SDN 或 OpenTCP [13] 架构下实现集中式网络控制提供了可能）。
2. **一种利用在线学习理论中梯度上升算法的速率控制方案，在稳定性与响应性之间取得更优权衡。**我们证明，该速率控制方案能够保证快速收敛至由效用函数所确立的均衡点，并引入线性回归与低通滤波等额外技术，以应对测量噪声对速率控制的影响。
3. **在受控环境、真实家庭互联网场景以及视频流应用下，对 PCC Vivace、PCC Allegro、BBR 及多种 TCP 变体进行了广泛实验。**主要亮点包括：在快速变化的网络条件下性能显著提升（相比 PCC Allegro 丢包率降低 70%、吞吐量提高 72.5%，相比 BBR 中位吞吐量提升约 20%）；收敛速度比 Allegro 快约 2 倍，稳定性比 BBR 好约 2 倍；在多流并发场景下视频缓冲时间比 BBR 减少 57%；以及显著改善的 TCP 友好性。

我们绝不认为 Vivace 是拥塞控制研究的终点。在复杂且充满噪声的环境中仅凭有限信息快速而准确地优化速率极具挑战性；我们也指出，在仿真的 LTE 环境中，专为该场景设计的白盒模型方法 Sprout [32] 优于 Vivace，这留待未来进一步研究。尽管如此，Vivace 仍然代表了整体上的重大进步，展示了坚实的学习理论基础如何带来切实的工程收益。

## 2 通过在线学习实现速率控制 {#rate-control-through-online-learning}

从在线学习的视角来看，第 1 节所述挑战自然归属于机器学习与博弈论中的在线优化范畴 [16, 37]（亦称“无悔学习”，no-regret learning）。在线学习为不确定性下的决策提供了有用而强大的抽象。在在线学习设定中，决策者反复在可用策略之间做出选择，只有做出选择之后，决策者才能以所得效用值的形式获知该策略的后果。最先进的在线学习算法即使在对环境完全不确定的情况下——即不对策略选择与所产生效用值之间的关系做任何假设或推断——也能提供可证明的保证（即经典的“无悔”保证 [16, 37]）。此外，博弈论的研究结果表明，在线学习算法之间能够良好协作：在适当条件下，当存在多个决策者时，全局收敛到稳定均衡是有保证的。

受此启发，我们将在线学习的思想与工具引入互联网速率控制。速率控制可自然地建模为如下在线学习任务：流量发送端反复在不同的发送速率间进行选择；在以某一速率发送“足够长”的时间后，发送端通过将聚合统计量（例如实际有效吞吐量 goodput、丢包率、平均延迟）转化为数值效用值来获知其性能后果，并据此调整发送速率。值得注意的是，将在线学习应用于速率控制尤为棘手，因为网络向发送端提供的反馈往往非常有限，因此有时难以精确测定以某一速率发送所获得的效用。

PCC [11] 是迈向基于在线学习的拥塞控制的有益一步。其核心架构如下：时间被划分为连续的区间，称为监控间隔（Monitor Interval, MI），每个 MI 用于“测试”以特定速率发送的性能表现。PCC 将一个 MI 内发送数据包的选择性确认（SACK）聚合为上述有意义的性能指标，并将这些指标输入效用函数以转化为一个数值。PCC 的速率控制模块持续朝效用最有利的方向调整发送速率。

然而，[11] 中 PCC Allegro 的具体实现远未发挥在线学习的全部潜力。首先，Allegro 所选用的效用函数带有一定的随意性。虽然 [11] 证明该选择在某些场景下能带来理想性质，但当效用函数具备延迟感知能力时，公平收敛并无理论保证；参数设置中的根本权衡难以推导；而且当采用不同效用函数的 Allegro 发送端相互竞争时会发生什么，也缺乏理论理解。其次，Allegro 在决定步长时本质上忽略了效用中所蕴含的幅度信息。

<figure markdown>
  ![基于效用的速率控制](../assets/pcc-vivace-online-learning-cc/fig1-utility-rate-control.png){ loading=lazy }
  <figcaption><strong>图 1：</strong>基于效用的速率控制。</figcaption>
</figure>

假设 Allegro 的效用函数如图 1 所示，其中 <i>C</i> 为单条链路的容量。考虑 Allegro 发送端的两个可能初始速率 <i>r</i><sub>1</sub> 和 <i>r</i><sub>2</sub>（<i>r</i><sub>1</sub> &lt; <i>C</i> ≪ <i>r</i><sub>2</sub>）。从 <i>r</i><sub>1</sub> 出发时，Allegro 发送端会以固定步长 <i>ε</i> &gt; 0 将速率提高到 <i>r</i><sub>1</sub>(1 + <i>ε</i>)；而从 <i>r</i><sub>2</sub> 出发时，则会降低到 <i>r</i><sub>2</sub>(1 − <i>ε</i>)。直观上，这种速率调整并非最优：过小的 <i>ε</i> 会导致从 <i>r</i><sub>2</sub> 下降得非常缓慢，从而拉长收敛时间；而过大的 <i>ε</i> 则会使速率从 <i>r</i><sub>1</sub> 跃升过多，越过最优点。事实上，任何固定的增减步长在某些情况下都必然过大、在另一些情况下又必然过小，导致响应性或收敛性次优。

Allegro 较为朴素的速率控制方案与其临时拼凑的效用函数相结合，使其无法在快速变化的网络条件下取得良好表现，无法缓解缓冲区膨胀，其收敛速度与稳定性的权衡虽优于 TCP 但仍不理想，在收敛时还会产生较高丢包率，并且对 TCP 过于激进。因此，尽管架构颇具前景，[11] 中 PCC 的实际实例化仍远非最优。

为克服这些缺陷，Vivace 的设计借鉴了在线凸优化 [12, 16, 37] 的丰富文献，替换了 PCC 高层架构中两个关键组件的实现：（1）效用函数框架，以及（2）学习型速率控制算法。第一，Vivace 采用一种受学习理论启发的新效用推导框架 [12]，保证多个竞争的 Vivace 发送端收敛到一个唯一、稳定、公平且接近最优的速率配置。第二，Vivace 采用可证明最优的基于梯度上升的无悔在线优化 [37] 来调整发送速率，不仅考虑效用更优的方向（增或减），还考虑增减速率对效用影响的幅度。

**无悔学习。**在线学习理论中的经典目标是最小化遗憾（regret）。此处我们非正式地阐述无悔对拥塞控制的含义，完整论述见 [16, 37]。像 Vivace 这样的“无悔”速率控制协议保证：在时间渐近意义上，其速率选择所获得的效用不逊于事后看来最优的固定发送速率。

无悔保证之所以有价值，原因有二。首先，无悔为单个发送端在所有网络条件下——即便是高度动态或对抗性选择的网络条件（在模型范围内）——都提供了形式化的性能保证。我们相信 Vivace 是首个提供此类保证的拥塞控制方案。其次，无悔为理论分析提供了强有力的视角，我们可以借此形式化地分析多个无悔发送端竞争时的收敛性（即便各发送端采用异构效用函数），并刻画非拥塞丢包容忍度与收敛时丢包率之间的权衡。

**无悔的局限性。**由于无悔将性能与最优固定策略进行比较，该保证在动态环境中的质量取决于协议最小化“遗憾”的速度 [16]。如果从任意初始状态出发，遗憾都能在 <i>T</i> 个时间单位内衰减到足够低的水平，那么无悔保证就适用于每 <i>T</i> 个时间单位内的最优固定策略。从实验来看（第 5.1.4 节），Vivace 能够迅速适应网络条件的变化。

当然，相对于最优动态策略的近似最优保证会更加理想。然而，这类保证通常需要对环境做出假设（例如网络行为具有高度规律性），而 Vivace 的设计选择是避免此类假设。尽管如此，量化真实世界网络在多大程度上足够可预测（例如通过机器学习）以改进速率选择，仍是未来研究的一个重要方向。

**PCC Allegro 与 PCC Vivace 对比。**与 PCC Allegro 相比，PCC Vivace 的效用框架：（1）引入延迟感知，缓解了缓冲区膨胀及其导致的丢包和延迟膨胀问题；（2）可扩展至具有不同效用函数的异构发送端，实现灵活的网络资源分配；（3）对 TCP 表现出更友好的行为，更适合现实世界部署。此外，Vivace 的速率控制算法：（1）提供更快、更稳定的收敛；以及（2）在网络条件变化时反应更迅速。

## 3 Vivace 的效用框架 {#vivaces-utility-framework}

Vivace 将时间划分为连续的监控间隔（MI）。在每个 MI 结束时，发送端 <i>i</i> 使用如下效用函数，将该 MI 收集到的性能统计量转化为一个数值效用值：

<p style="text-align: center;"><i>u</i>(<i>x<sub>i</sub></i>, d(<i>RTT<sub>i</sub></i>) / d<i>T</i>, <i>L<sub>i</sub></i>) = <i>x<sub>i</sub><sup>t</sup></i> − <i>b</i> <i>x<sub>i</sub></i> · d(<i>RTT<sub>i</sub></i>) / d<i>T</i> − <i>c</i> <i>x<sub>i</sub></i> × <i>L<sub>i</sub></i>, &nbsp;&nbsp; (1)</p>

其中 0 &lt; <i>t</i> &lt; 1，<i>b</i> ≥ 0，<i>c</i> &gt; 0，<i>x<sub>i</sub></i> 是发送端 <i>i</i> 的发送速率，<i>L<sub>i</sub></i> 是其观测到的丢包率。项 d(<i>RTT<sub>i</sub></i>) / d<i>T</i> 是在该 MI 期间观测到的“RTT 梯度”（RTT gradient），即该 MI 内经历的延迟增长速率。参数 <i>b</i>、<i>c</i>、<i>t</i> 均为常数。直观而言，上述形式的效用函数通过 <i>x<sub>i</sub><sup>t</sup></i> 奖励吞吐量的提升，并通过 <i>b x<sub>i</sub></i> · d(<i>RTT<sub>i</sub></i>) / d<i>T</i> 与 <i>c x<sub>i</sub></i> × <i>L<sub>i</sub></i> 分别惩罚延迟的增长和丢包。接下来我们阐述该框架下效用函数的性质，形式化分析详见 [2]。

为了理解 Vivace 的效用函数为何不采用延迟的绝对值而使用 RTT 梯度，考虑以下例子：在一条拥有大缓冲区的链路上，单个发送端在一个 MI 内以两倍于链路容量的速率发送数据；在下一个 MI，它尝试了一个略低但仍超过容量的速率。此时，由于链路队列在继续拉长，发送端在第二个 MI 中经历的绝对延迟会高于第一个 MI，尽管降低速率显然是正确的选择。为了在单个 MI 内就能学习到降低速率更有利，发送端需要考察的是延迟增长或下降的速率。

效用函数中参数 <i>b</i>、<i>c</i> 和 <i>t</i> 的取值，对多 Vivace 发送端竞争时均衡点的存在性，以及均衡点处的延迟和拥塞丢包有着决定性影响。受篇幅所限，本节所有定理的完整证明均见于 [2]。

### 3.1 稳定性与公平性 {#stability-and-fairness}

当 <i>t</i> ≤ 1 时，式 (1) 中的效用函数族在博弈论中属于“社会凹”（socially-concave）类别 [12]。当此类效用函数与 Vivace 在线学习速率控制方案的理论模型（见第 4 节）相结合时，既能从单个发送端的角度保证高性能，又能确保快速收敛至全局速率配置 [16, 37]。具体而言，考虑 <i>n</i> 个发送端在一条带 FIFO 队列的瓶颈链路上竞争的网络模型。以下定理表明系统将收敛到一个公平均衡：

**定理 1。**当 <i>n</i> 个 Vivace 发送端共享一条瓶颈链路，且每个 Vivace 发送端 <i>i</i> 的效用函数如式 (1) 所定义时，各发送端的发送速率将收敛到一个固定配置 (<i>x</i><sub>1</sub><sup>*</sup>, …, <i>x<sub>n</sub></i><sup>*</sup>)，满足 <i>x</i><sub>1</sub><sup>*</sup> = <i>x</i><sub>2</sub><sup>*</sup> = … = <i>x<sub>n</sub></i><sup>*</sup>。

我们进一步分析均衡状态下的延迟。理想情况下，收敛后的延迟不应超过基础 RTT（base RTT），即链路缓冲区未被占用时的 RTT。定理 2 表明，通过对参数 <i>b</i> 进行恰当赋值，Vivace 可以实现这一目标。

**定理 2。**设 <i>C</i> 表示瓶颈链路的容量。若 <i>b</i> ≥ <i>t</i> <i>n</i><sup>2−<i>t</i></sup> <i>C</i><sup><i>t</i>−1</sup>，则在唯一稳定配置下的延迟等于基础 RTT。

### 3.2 随机丢包与拥塞的权衡 {#random-loss-vs-congestion}

非拥塞丢包（由有损无线链路、路由器端口抖动等引起）在当今互联网中十分常见 [8]。如果一个速率控制协议在不超过 <i>p</i> 的随机丢包率下不会降低其发送速率，我们称该协议具有 **<i>p</i>-丢包弹性**（<i>p</i>-loss-resilient）。

要使 Vivace 具有 <i>p</i>-丢包弹性，我们需要将上述效用函数框架中的 <i>c</i> 设为 <i>c</i> = <i>t C</i><sup><i>t</i>−1</sup> / <i>p</i>（详见 [2]）。然而，容忍更高的随机丢包是要付出代价的。为简化分析，假设 <i>b</i> = 0（即效用函数纯粹基于丢包）。下面的定理刻画了随机丢包弹性与大量发送端竞争所引发的丢包之间的联系。

**定理 3。**在一个由 <i>n</i> 个 Vivace 发送端组成的系统中，若每个发送端均具有 <i>p</i>-丢包弹性，则均衡状态下（无随机丢包时）每个发送端 <i>i</i> 的丢包率 <i>L</i> 满足：

<p style="text-align: center;"><i>p</i> = (<i>n L</i> − <i>L</i> + 1) / ((1 − <i>L</i>)<sup>1−<i>t</i></sup> <i>n</i><sup>2−<i>t</i></sup>). &nbsp;&nbsp; (2)</p>

为了用简化代数直观说明定理 3[^1]，假设 <i>t</i> = 1 且 <i>b</i> = 0。能够容忍随机丢包率 <i>p</i> 意味着效用函数 <i>u</i> 的导数满足：

<p style="text-align: center;"><i>u̇</i> = 1 − <i>c p</i> ≥ 0，因此 <i>c</i> ≤ 1 / <i>p</i>。</p>

将 <i>t</i> = 1 代入式 (2)，我们发现在 <i>n</i> 个 Vivace 发送端共享一条链路的系统中，当 <i>n</i> &gt; <i>c</i> 时（若 <i>n</i> &lt; <i>c</i>，则 <i>L</i> = 0），各发送端在均衡状态（由定理 1 保证 Vivace 必然收敛于此）下经历的丢包率为：

<p style="text-align: center;"><i>L</i> = <i>p</i> · (<i>n</i> − 1 / <i>p</i>) / (<i>n</i> − 1)。</p>

当 <i>n</i> → ∞ 时，收敛时的拥塞丢包率趋近于随机丢包弹性 <i>p</i>！因此，承受更高的随机丢包是以大量发送端竞争收敛时遭受更高拥塞丢包为代价的。我们对 TCP、BBR 和 Allegro 的实验也显示出类似的权衡，表明这是当前拥塞控制框架面临的一个普遍障碍。

### 3.3 异构发送端 {#heterogeneous-senders}

至此，我们的讨论都集中在同构发送端（即采用相同效用函数）的场景。然而，我们的效用框架同样允许我们推理具有不同效用函数的异构 Vivace 发送端在共享链路上竞争时的交互行为。

近期关于基于 SDN 的流量工程 [17, 18] 和大数据系统网络优化 [9] 的研究表明，传输层同样存在资源分配的需求。然而，全局地向传输层连接分配网络资源通常涉及复杂的端主机限速机制，或依赖网络内部的隔离机制。OpenTCP [13] 提出通过调整 TCP 参数或切换 TCP 变体来分配带宽；但由于 TCP 缺乏用于全局网络资源分配的直接控制旋钮，OpenTCP 不得不借助巧妙的“变通手段”和复杂的反馈回路来间接实现此类控制。

相比之下，Vivace 的效用函数框架为资源分配提供了天然的灵活性。作为一个具体示例，考虑如下基于丢包的效用函数：

<p style="text-align: center;"><i>u</i>(<i>x<sub>i</sub></i>, <i>L<sub>i</sub></i>) = <i>x<sub>i</sub></i> − <i>c<sub>i</sub></i> <i>x<sub>i</sub></i> (1 / (1 − <i>L<sub>i</sub></i>) − 1). &nbsp;&nbsp; (3)</p>

与第 3 节中的效用函数类似，该效用函数同样会诱导出一个唯一且稳定的速率配置，Vivace 发送端保证收敛于此（更形式化地说，它也是“社会凹”的）。现在假设 <i>n</i> 个 Vivace 发送端共享一条链路，目标是通过为每个发送端分配速率 <i>x<sub>i</sub></i>（满足 ∑<sub><i>j</i>∈<i>N</i></sub> <i>x<sub>j</sub></i> = <i>C</i>）来分配链路带宽 <i>C</i>。则有：

**定理 4。**在一个由 <i>n</i> 个 Vivace 发送端组成的系统中，若每个发送端的效用函数均采用式 (3) 的形式，且对每个 <i>i</i> ∈ [<i>n</i>]，将式 (3) 中的丢包惩罚系数设为 <i>c<sub>i</sub></i> = <i>C</i> / <i>x<sub>i</sub></i><sup>*</sup>，则系统将收敛至速率配置 <i>x</i><sub>1</sub><sup>*</sup>, <i>x</i><sub>2</sub><sup>*</sup>, …, <i>x<sub>n</sub></i><sup>*</sup>。

由此可见，只需调节 Vivace 的参数 {<i>c<sub>i</sub></i>}，就可以在均衡状态下灵活调整分配给各个发送端的带宽。我们在第 5 节中通过实验验证了这一结论。

## 4 Vivace 的速率控制 {#vivaces-rate-control}

Vivace 的速率控制从慢启动阶段开始：发送端在每个 MI 将发送速率加倍，并在经验测得的效用值首次下降时永久退出慢启动。随后，它进入在线学习阶段，这也是本节的重点。

### 4.1 核心思想与挑战 {#key-idea-and-challenges}

Vivace 的在线学习阶段采用在线梯度上升（online gradient-ascent）学习方案来选择传输速率。从在线优化理论的视角来看，这一速率控制算法极具吸引力 [12, 16, 37]。具体而言，当效用函数严格凹（原文作 strictly convex，结合极大化效用语境即满足 <i>t</i> &lt; 1 时的社会凹条件）——这在我们的效用函数式 (1) 中当 <i>t</i> &lt; 1 时得以满足——以下两条理想性质成立（证明见 [2]）：（1）每个发送端都能保证使用 Vivace 在渐近意义上不逊于事后最优的固定发送速率，即在线学习文献中所称的“无悔”保证 [12, 16, 37]。这一保证非常强，即便发送端面对对抗性环境依然成立；但它的局限在于，性能是相对于实际经历的网络条件历史来衡量的，而非相对于采用其他速率时可能引发的网络条件。（2）当多个发送端共享同一链路时，系统保证快速收敛到均衡点。

从理论上讲，将梯度上升应用于速率控制意味着：从某个初始传输速率出发，反复通过采样估计 <i>γ</i>——即效用函数关于发送速率的梯度——并以 <i>θγ</i> 调整速率，其中 <i>θ</i> 初始设为一个很大的正数，并随时间推移逐渐衰减至 0。然而，在实践中实现这一过程面临着不小的工程挑战。

第一个挑战是决定速率应当增加或减少的幅度。上述理论速率调整规则存在两个严重问题：（a）初始步长可能极其庞大，导致发送端在几十毫秒内在极低速率（如 1 Mbps）与极高速率（如 500 Mbps）之间剧烈跳变，造成严重丢包和延迟膨胀；（b）随着时间推移 <i>θ</i> 逐渐衰减，速率变化变得微乎其微，导致对新释放带宽等网络条件变化的响应极为迟缓。

第二个挑战在于估计 <i>γ</i> 这一基础任务本身。当环境充满噪声时——例如多发送端间的复杂交互、非拥塞丢包，或与长期拥塞无关的微突发（microbursts）——该如何处理？下面我们解释 Vivace 如何应对这些问题。

### 4.2 将效用梯度转化为速率调整 {#translating-utility-gradients-to-rates}

Vivace 的在线学习算法首先计算效用函数的梯度。假设当前发送速率为 <i>r</i>。在接下来的两个 MI 中，发送端将分别测试速率 <i>r</i>(1 + <i>ε</i>) 和 <i>r</i>(1 − <i>ε</i>)，计算对应的数值效用 <i>u</i><sub>1</sub> 和 <i>u</i><sub>2</sub>，并将效用函数的梯度估计为：

<p style="text-align: center;"><i>γ</i> = (<i>u</i><sub>1</sub> − <i>u</i><sub>2</sub>) / (2 <i>ε</i> <i>r</i>)。</p>

随后，Vivace 利用 <i>γ</i> 推断速率调整的方向和幅度，选择新计算出的速率，并重复上述过程。

为了将 <i>γ</i> 转化为速率变化量，Vivace 从一个相当低的“转换因子”（conversion factor）起步，并随着对其决策信心的增强而增大该转换因子。具体而言，<i>θ</i> 初始设为一个保守的小值 <i>θ</i><sub>0</sub>，因此最初的速率变化为 Δ<i>r</i> = <i>θ</i><sub>0</sub><i>γ</i>（即 <i>r</i><sub>new</sub> = <i>r</i> + <i>θ</i><sub>0</sub><i>γ</i>）。我们引入了**置信放大器**（confidence amplifier）的概念：直观上，当发送端连续多次决定沿同一方向（持续提速或持续降速）调整速率时，置信放大器随之增大。置信放大器是一个单调非减函数，为任意整数 <i>τ</i> ≥ 0 赋予一个实数值 <i>m</i>(<i>τ</i>)。当发送端连续做出 <i>τ</i> 次同向速率调整决策后，<i>θ</i> 被设为 <i>m</i>(<i>τ</i>)<i>θ</i><sub>0</sub>（因此速率变化为 Δ<i>r</i> = <i>m</i>(<i>τ</i>)<i>θ</i><sub>0</sub><i>γ</i>）。令 <i>m</i>(0) = 1 意味着初始速率变化即为前述的 <i>θ</i><sub>0</sub><i>γ</i>。当速率调整方向发生反转（由增转减或由减转增）时，<i>τ</i> 重置为 0（上述过程重新开始）。

由于测量不可靠或相邻 MI 间网络条件剧烈变化，采样得到的效用梯度可能异常偏大。例如，在探测 <i>r</i>(1 − <i>ε</i>) 时恰逢突发丢包，而在探测 <i>r</i>(1 + <i>ε</i>) 时没有丢包，就可能产生极大的 <i>γ</i>，进而导致速率骤增并严重超出链路容量。为此，我们引入了**动态变化边界**（dynamic change boundary）<i>ω</i> 机制。每当 Vivace 计算出的速率变化量 Δ<i>r</i> 超过 <i>ωr</i> 时，实际生效的速率变化会被截断为 <i>ωr</i>。动态变化边界初始化为预设值 <i>ω</i> = <i>ω</i><sub>0</sub>，每当 Δ<i>r</i> 超过该边界时逐步放宽，而当 Δ<i>r</i> 未超界时则相应收紧。具体而言，在连续 <i>k</i> 次基于梯度的速率变化 Δ<i>r</i> 超过动态变化边界后，<i>ω</i> 更新为 <i>ω</i> = <i>ω</i><sub>0</sub> + <i>k</i> · <i>δ</i>（其中 <i>δ</i> &gt; 0 为预设常数）。每当 Δ<i>r</i> ≤ <i>r</i> · <i>ω</i> 时，Vivace 会重新校准 <i>ω</i> = <i>ω</i><sub>0</sub> + <i>k</i> · <i>δ</i> 中的 <i>k</i>，使其取满足 Δ<i>r</i> ≤ <i>rω</i> 的最小非负整数值。当速率调整方向反转时（例如由增转减），<i>k</i> 重置为 0。

### 4.3 应对不可靠的统计信息 {#contending-with-unreliable-statistics}

通常而言，精确的测量需要较长的观测时间，但这会拖慢对变化环境的响应速度。下面讨论 Vivace 为解决这一矛盾所引入的机制。

**通过线性回归估计 RTT 梯度。**MI <i>x</i> 内的 RTT 梯度 d(<i>RTT<sub>x</sub></i>) / d<i>t</i> 原本可以通过比较该 MI 中第一个和最后一个发送数据包的 RTT 来估算。为了更准确地估计 RTT 梯度，我们采用线性回归：Vivace 收集该 MI 内各数据包的二维数据点（采样数据包 RTT，采样时间），并将线性回归所得斜率（“<i>β</i> 系数”）作为 RTT 梯度。

**对 RTT 梯度进行低通滤波。**非拥塞引起的延迟抖动时常发生，例如物理层丢包恢复（尤其在无线链路上）、软件数据包处理设备、转发路径抖动，或者仅仅是端主机网络协议栈处理时间带来的测量误差。当 Vivace 采用延迟敏感的效用函数时，这些抖动可能导致误判。为此，Vivace 采用低通滤波机制，将小于阈值 <i>flt</i><sub>latency</sub> 的延迟梯度测量值视为 0，从而忽略微小而短暂的延迟抖动。

**对异常测量进行二次复核。**有时测量会产生“反直觉”的观测结果。我们专门针对“发得越快反而丢包率越低”的情形进行处理。尽管我们总体上避免对网络做假设，但在复杂条件下，提高发送速率也极不可能成为降低丢包的原因；更可能的情况是测量噪声或网络条件发生了变化（例如另一个发送端降低了速率）。在此异常情况下，Vivace 会重新测试同一对速率进行“二次复核”（double check）。如果复核后两个速率谁的效用更高这一结论保持一致，Vivace 就取两次效用梯度的平均值；否则就丢弃最初的异常测量结果。[^2]

**MI 超时。**一般情况下，一个 MI 内发送的所有数据包的状态信息会在大约一个 RTT 后返回。然而，在网络条件突变时，大量数据包可能丢失或被严重延迟，Vivace 在突变之前所做的测量便不再有意义。因此，如果超过给定超时时间 <i>T</i><sub>timeout</sub>（若干个 RTT）后，Vivace 仍未获知某个 MI 内所有已发数据包的去向，它就会将发送速率减半。

### 4.4 TCP 友好性 {#tcp-friendliness}

新型拥塞控制方案的一个常见要求是与现有 TCP 连接（例如 CUBIC）公平共享带宽。追求完美的 TCP 友好性可能与实现高性能相冲突，因为拥塞控制协议既不能在 TCP 连接退避时激进地抢占其释放的空闲带宽，又需要在同一个 TCP 连接终止时迅速接管其释放的带宽。我们推测，任何基于丢包的协议在本质上都很难在保持持续高性能的同时对 TCP 做到完全公平；最好的情况也不过是不要过度压制 TCP。更糟糕的是，延迟感知型协议往往会被当今主流的基于丢包的 TCP CUBIC 彻底压制。例如，由于 TCP CUBIC 持续填满网络缓冲区导致延迟偏离最小延迟，FAST TCP [29] 会不断退避。

那么，速率控制协议如何才能既优化延迟，又避免被基于丢包的 TCP 连接“饿死”呢？我们认为，Vivace 的效用函数与速率控制算法的结合在这一方向上迈出了一大步。非正式地说，Vivace 体现了这样一种目标：“只有当你的速率选择能产生影响时，才去关心延迟。”为理解这一点，先考虑 Vivace 发送端独占某条链路的场景：它尝试了两个均超过链路带宽的速率，且此时链路缓冲区尚未填满。Vivace 的效用函数会给较低的速率赋予更高的效用值，因为两者的有效吞吐量和丢包率相同，但较低速率的延迟梯度更小。因此，在这种情境下，Vivace 发送端表现出延迟敏感特性并降低传输速率。

再考虑另一种场景：Vivace 发送端与许多基于丢包的协议（如 TCP CUBIC）共享一条已被高度利用的链路，缓冲区因此几乎始终处于满载状态。此时，当 Vivace 发送端测试不同速率时，它观测到的延迟梯度始终接近于 0，从而不再受延迟项制约，能够与 TCP 发送端竞争链路容量——实质上自动转变为一种基于丢包的协议。我们在第 5.3 节中的实验结果印证了这一直觉。

## 5 实现与评估 {#implementation-and-evaluation}

我们基于 UDT [14] 实现了一个用户态的 Vivace 原型。根据第 3 节的理论分析，我们为 <i>t</i>、<i>b</i>、<i>c</i> 选定了具体参数：首先设 <i>t</i> = 0.9，以满足效用函数族中 <i>t</i> &lt; 1 的要求，再据此调整其余参数；根据定理 2，设 <i>b</i> = 900，以便（在理论上）在 1000 Mbps 瓶颈链路上支持多达 1000 个竞争发送端而不产生延迟膨胀；根据第 3.2 节的公式 <i>c</i> = <i>t C</i><sup><i>t</i>−1</sup> / <i>p</i>，设 <i>c</i> = 11.35，以容忍最高 5% 的随机丢包率。我们认为这些在实践中都是合理的设计选择，同时指出我们的理论分析支持针对其他场景对参数进行调优。除非另有说明，我们的评估均使用表 1 中的默认参数值。对于 BBR，我们使用 Linux net-next 内核 v4.10 [3]。

| 参数 | 默认值 |
| --- | --- |
| 监控间隔时长（MI duration） | 1 RTT |
| 采样步长 <i>ε</i> | 0.05 |
| 初始转换因子 <i>θ</i><sub>0</sub> | 1 |
| 初始动态边界 <i>ω</i><sub>0</sub> | 0.05 |
| 动态边界增量 <i>δ</i> | 0.1 |
| RTT 梯度滤波阈值 <i>flt</i><sub>latency</sub> | 0.01 |
| MI 超时时间 <i>T</i><sub>timeout</sub> | 4 RTT |
| 置信放大器 <i>m</i>(<i>τ</i>) | <i>τ</i>（<i>τ</i> ≤ 3）；2<i>τ</i> − 3（<i>τ</i> &gt; 3） |

*表 1：Vivace 的速率控制默认参数。*

**实验设置。**我们在仿真的真实网络条件、真实互联网以及仿真应用场景下汇报 Vivace 的实验结果。为了清晰地区分 Vivace 与丢包相关的性质和与延迟相关的性质，部分实验还会评估延迟惩罚系数 <i>b</i> = 0 的纯丢包版 Vivace。我们将该变体称为 **Vivace-Loss**，将采用默认参数配置的 Vivace 称为 **Vivace-Latency**。

### 5.1 持续的高性能 {#consistent-high-performance}

#### 5.1.1 随机丢包弹性 {#resilience-to-random-loss}

我们在 Emulab [30] 上评估了单流场景下 Vivace 在带宽 100 Mbps、RTT 30 ms、缓冲区 75 KB 且随机丢包率变化的链路上的吞吐量，并与 Allegro、BBR 及两种 TCP 变体进行对比（原文图 2）。结果显示，当随机丢包率不超过 3% 时，两种 Vivace 变体与 Allegro 均能达到超过 90 Mbps 的吞吐量，并在丢包率达到 3.5% 前保持在 80 Mbps 以上。超过该点后，对应于效用函数中设定的 5% 丢包容忍度，它们的吞吐量降至链路容量的 1/10。Vivace 在接近 4% 随机丢包时未能达到满容量，是因为临时性的突发丢包在某些监控间隔内可能超过 5%。

BBR 在高达 15% 的丢包率下仍能保持接近满容量的吞吐量。通过调整 Vivace 的效用参数 <i>c</i>，我们同样可以获得如此高的随机丢包弹性。然而，我们在第 3.2 节的理论洞见和第 5.2.2 节的后续实验均表明，BBR 更高的丢包弹性会在多流竞争时诱发同等量级的拥塞丢包，我们认为这并非合理的设计取舍。最后，实验还显示 Vivace 相比 TCP 家族协议实现了 20–50 倍的性能提升。

#### 5.1.2 卫星链路上的高性能 {#high-performance-on-satellite-links}

我们按照 [11] 的配置搭建了一条仿真卫星链路：带宽 42 Mbps、RTT 800 ms、随机丢包率 0.74%（原文图 3）。Vivace-Loss 和 Vivace-Latency 的吞吐量至少与 Allegro 持平，并优于所有其他协议。具体而言，在 7.5 KB 缓冲区下，Vivace 达到超过 90% 的链路容量，比 BBR 高出 40% 以上。当缓冲区增至 1000 KB 时，两种 Vivace 变体仍比 BBR 高出至少 20%，而此时 Allegro 的吞吐量开始下降。相比表现最好的 TCP 变体，我们还观测到 20–300 倍的性能提升。

#### 5.1.3 无缓冲区膨胀的高吞吐量 {#high-throughput-without-bufferbloat}

为展示 Vivace 延迟感知且可证明公平的效用函数框架的效果，我们在 Emulab 上评估了其在瓶颈带宽 100 Mbps、RTT 30 ms、缓冲区大小变化的链路上的吞吐量与延迟性能。

<figure markdown>
  ![Vivace 在浅缓冲区下实现更优性能](../assets/pcc-vivace-online-learning-cc/fig4-shallow-buffer.png){ loading=lazy }
  <figcaption><strong>图 4：</strong>Vivace 能在浅缓冲区下取得更优性能：（a）高容量利用率；（b）低丢包率；（c）可忽略的 RTT 溢出。</figcaption>
</figure>

在吞吐量方面，如图 4(a) 所示，要达到 90 Mbps 以上，Vivace、BBR 和 Allegro 仅需 7.5 KB 的浅队列，比 CUBIC 所需缓冲区小 95%。

接下来我们考察各协议在实现最小延迟膨胀和近乎无损传输（丢包率低于 0.5%）时所需的最小缓冲区。如图 4(b) 所示[^3]，Vivace-Latency 仅需 13.5 KB 缓冲区即可保证近乎零丢包（低于 0.5%），分别比 CUBIC、Vegas、Illinois 和 BBR 少 55%、70%、74.3% 和 91%。与此同时，随着最大缓冲区长度增加，Vivace-Loss 和 Allegro 表现出有趣的现象：起初与所有协议一样，随着缓冲区足以吸收数据包到达的固有随机性，它们的丢包率下降；但随后丢包率反而上升，因为更大的缓冲区（会被这些协议填满）拉长了 RTT，减缓了缓冲区偶尔溢出时的反应速度。即便如此，Vivace-Loss 在所有情况下的丢包率仍低于 Allegro。

最后，图 4(c) 比较了延迟膨胀比（latency inflation ratio），其定义为第 95 百分位自致 RTT 增量除以给定缓冲区大小下可能的最大延迟膨胀（即缓冲区满载时的排队延迟）。Vivace-Latency 的延迟膨胀比始终保持在极低水平，其绝对 RTT 溢出始终低于 2 ms。相比之下，TCP Illinois 和 BBR 在缓冲区高达 300 KB 时延迟膨胀比仍接近 100%（即缓冲区几乎始终满载）。当缓冲区大至 2 BDP（750 KB）时，Vivace-Latency 的延迟膨胀比仍比 BBR 低 90% 以上。BBR 的性能劣势可能源于其对缓冲区大小的白盒假设。Vegas 虽在延迟膨胀上表现良好，但代价是牺牲了充分利用可用带宽的能力（如图 4(a) 所示）。不出所料，Vivace-Loss、Allegro 和 TCP CUBIC 由于缺乏延迟感知能力，其延迟膨胀比均接近 100%。[^4] 总之，Vivace 同时实现了卓越的延迟感知能力与高吞吐量。

#### 5.1.4 对网络变化的快速响应 {#swift-reaction-to-changes}

接下来我们展示 Vivace 的在线学习速率控制如何显著提升对动态变化网络条件的响应能力。

<figure markdown>
  ![Vivace 适应快速变化的网络条件](../assets/pcc-vivace-online-learning-cc/fig5-changing-network.png){ loading=lazy }
  <figcaption><strong>图 5：</strong>Vivace 能够适应快速变化的网络条件：（a）实现高容量利用；（b）保持适中丢包；（c）更灵敏的延迟感知响应。</figcaption>
</figure>

**仿真动态变化网络。**我们首先在 Emulab 上构建了一个动态网络：RTT、瓶颈带宽和随机丢包率每 5 秒均按均匀分布重新采样，范围分别为 10–100 ms、10–100 Mbps 和 0–1%。对每个协议重复运行 100 次实验，每次持续 500 秒，统计平均吞吐量和丢包率的累积分布。我们也评估了 Allegro 的延迟感知效用函数版本（记为 Allegro-Latency，该函数不保证公平性与收敛性）。

图 5(a) 表明 Vivace-Loss 取得了最高的平均吞吐量。定量来看，其中位吞吐量达到 49 Mbps，为理论最优值的 88.3%，相比 Allegro、BBR、Allegro-Latency、TCP Illinois 和 CUBIC 分别提升了 5.4%、25.6%、72.5%、5.7 倍和 15.3 倍。Vivace-Latency 的表现与 Allegro 相近，中位吞吐量仍比 BBR、Allegro-Latency、TCP Illinois 和 CUBIC 分别高出 17.9%、62.0%、5.3 倍和 14.3 倍。

为进一步展示 Vivace 的响应性，我们比较了不同协议的丢包率。如图 5(b) 所示，Vivace-Loss 和 Vivace-Latency 的中位丢包率仅为 4.9% 和 3.3%。具体而言，Vivace-Latency 的中位丢包率与 BBR 相当（但吞吐量更高），同时比 Allegro 和 Allegro-Latency 分别降低 55.7% 和 75.8%。这是因为当可用带宽骤降时，Allegro 的固定步长速率控制算法降速过慢。

图 5(c) 展示了若干协议随时间变化的行为。BBR 偶尔会出现速率骤降；我们发现这与延迟上升相关，BBR 对此反应不佳。当带宽下降时，Allegro 的降速慢于 Vivace-Loss，这也解释了其较高的丢包率。

**LTE 网络。**正如 [32, 36] 所指出的，一个更具挑战性的场景是 LTE 环境：极深的队列伴随着毫秒级剧烈波动的可用带宽。一方面，这种极端动态的环境需要较长的测量时间以滤除随机噪声；另一方面，如果 Vivace 测量耗时过长，网络条件可能已发生剧变，导致先前的测量失效。

我们使用 Mahimahi [26] 回放 [32] 提供的 Verizon-LTE 轨迹，将 Vivace 与 Allegro-Latency、BBR、CUBIC、Vegas 及 Sprout [32] 进行对比（原文图 6）。由于行为过于激进，Allegro 显著抬高了延迟，也未能提供良好的吞吐量。相比 BBR、Allegro-Latency 和 TCP CUBIC，Vivace-Loss 分别将自致延迟降低了 50.7%、94.9% 和 95.5%，而吞吐量仅分别降低了 16.3%、17.1% 和 23.4%。不过，Vivace 在该场景下仍非最优：与表现最好的 TCP（Vegas）相比，Vivace-Loss 吞吐量高 17.7%，但延迟也高出 21.6%。专为蜂窝网络设计、采用显式蜂窝链路测量模型并修改接收端反馈的 Sprout，其表现优于 Vivace-Loss，延迟低 75.2% 而吞吐量仅低 35.6%。此外，Vivace-Latency 受到高噪声延迟测量的拖累，吞吐量最低。

我们还测试了较小的延迟系数 <i>b</i> = 2。其代价是支持更少的竞争发送端，但 LTE 网络典型的资源分配机制 [34] 降低了大量并发流竞争的可能性。这一调整改善了性能，相比 Vegas 延迟降低 39.0%、吞吐量低 26.3%，但仍不及 Sprout。通过改进对高噪声环境的响应机制，Vivace 在 LTE 网络中的性能有望进一步提升，我们将其留待未来工作。

### 5.2 收敛性质 {#convergence-properties}

接下来我们证明，相比现有最优协议，Vivace 改善了收敛速度与稳定性之间的权衡，并通过实验验证了拥塞丢包与随机丢包弹性之间的权衡。

#### 5.2.1 收敛速度与稳定性 {#convergence-speed-and-stability}

**收敛的时序行为。**我们在 Emulab 上搭建了哑铃型拓扑，4 条流共享一条带宽 100 Mbps、RTT 30 ms、缓冲区 75 KB 的链路，以 1 秒粒度观测各协议的收敛过程（原文图 7）。Vivace 在竞争流之间实现了公平的速率收敛，且比 BBR 和 CUBIC 更稳定。与没有任何收敛保证的 Allegro-Latency 相比，Vivace 默认的延迟感知效用函数同时实现了显著更优的收敛速度与稳定性。

**更优的收敛速度-稳定性权衡。**我们复现了 [11] 中的实验，定量衡量收敛速度与稳定性之间的权衡。在带宽 100 Mbps、RTT 30 ms 的链路上，先让第一条流运行 10 秒（远长于其收敛所需时间），再启动第二条流。收敛时间定义为：从第二条流进入开始，到它首次能够将其发送速率维持在理想公平份额（50 Mbps）±25% 范围内并至少持续 5 秒的时刻为止所经历的时间。收敛稳定性定义为第二条流收敛后的吞吐量标准差。

<figure markdown>
  ![Vivace 的收敛速度与稳定性权衡曲线](../assets/pcc-vivace-online-learning-cc/fig8-tradeoff-curve.png){ loading=lazy }
  <figcaption><strong>图 8：</strong>更优的收敛速度与稳定性权衡曲线。</figcaption>
</figure>

为了绘制 Vivace 的权衡曲线，我们在一定范围内变化影响响应速度的参数（1.0 ≤ <i>θ</i><sub>0</sub> ≤ 1.5，0.05 ≤ <i>ω</i><sub>0</sub>, <i>δ</i> ≤ 0.1），展示所有结果点并标出左下方的帕累托前沿。图 8 显示，权衡平面在约 10 秒收敛时间处存在一堵“无形之墙”，无论是 TCP 变体还是 Allegro，即便牺牲稳定性也无法突破。有趣的是，BBR 和 Vivace 均穿透了这堵墙，而 Vivace 在默认配置下就取得了显著更优的权衡点：Vivace-Latency 和 Vivace-Loss 在保持与 Allegro 相当的收敛稳定性的同时，收敛时间缩短了近 60%；在与 BBR 收敛速度略快的前提下，两种 Vivace 变体的吞吐量标准差均降低了约 50%。这些改进充分展示了 Vivace 无悔在线学习方案的有效性。

不过，这里的任何协议都可以采用更激进的慢启动算法。作为一个简单示例，我们实现了一种对丢包（前 50 个丢包）和延迟膨胀（梯度小于 0.2）的“初始忽略”（initial ignorance）策略，结果使收敛速度比 BBR 快 37%，且稳定性更佳。总体而言，启动算法与长期速率控制正交，[22] 等更先进的技术同样可以改进 BBR 和 Allegro，我们将其留作未来工作。

#### 5.2.2 更低的丢包弹性代价 {#lower-price-for-loss-resilience}

正如第 3.2 节所分析的，随机丢包弹性是以发送端数量增加后收敛时持续丢包为代价的。重要的是，这只是在 Vivace 框架内承受随机丢包所必须支付的理论“最小代价”；由于多发送端交互带来的网络动态以及速率控制算法的效率限制，实际代价可能更高。

为了通过实验评估这一权衡，我们搭建了 RTT 为 30 ms 的实验环境，逐步增加并发竞争流数量，同时按比例增加 FIFO 队列链路的总带宽与缓冲区，使每条流平均保持 8 Mbps 带宽和 25 KB（接近 1 BDP）的缓冲区份额（原文图 9）。

我们观测到，Vivace-Loss 的丢包率收敛在 5% 的理论界限上。尽管 BBR 不属于 Vivace 的在线学习分析框架，但它展现出惊人相似的权衡：它能承受更高的随机丢包，但为此付出了远高于 Vivace 的代价（14% 丢包率）。虽然有人可能认为只要最终有效吞吐量达到满链路利用率，高拥塞丢包也无妨，但现实往往并非如此——例如，高丢包率会导致关键帧产生额外延迟，造成交互式应用或视频流卡顿；同时大量重传也会给移动设备带来额外的能耗负担。

鉴于这一发现，我们呼吁未来的拥塞控制设计审慎权衡这一矛盾。尽管 Allegro 同样具备与 Vivace 类似的 5% 随机丢包弹性，但由于其朴素的速率控制算法，它付出了更高的收敛丢包代价（9%）。定位为延迟感知协议的 BBR 也存在同样的问题。我们还观察到，尽管 Vivace-Latency 在单流时保持极低丢包率，但其丢包率仍会随并发发送端数量的增加而上升。这可能源于理论分析中未建模的因素，包括测量噪声以及大量发送端持续探测而非停留在完美均衡状态。我们希望在未来进一步研究此类拥塞丢包。

### 5.3 改善的 TCP 友好性 {#improved-friendliness-to-tcp}

我们在 RTT 为 30 ms 的瓶颈链路上，让一条新协议流（BBR、Allegro 或 Vivace）与数量递增的 CUBIC 流竞争。与前文相同，随着发送端数量增加，我们同步按比例扩大总带宽和瓶颈缓冲区以维持相同的单流份额。我们采用两组单流份额配置：(4 Mbps, 30 KB) 和 (8 Mbps, 5 KB)，分别对应 2 BDP 和 0.12 BDP 的缓冲区大小。图 10 展示了新协议流吞吐量与 CUBIC 流平均吞吐量之比。图中比值为 1 表示完全友好，比值越大表示对 CUBIC 越具侵略性。

<figure markdown>
  ![Vivace 对 TCP 更加友好](../assets/pcc-vivace-online-learning-cc/fig10-tcp-friendliness.png){ loading=lazy }
  <figcaption><strong>图 10：</strong>相比 Allegro 和 BBR，Vivace 对 TCP CUBIC 更加友好。</figcaption>
</figure>

Vivace-Latency 的表现完全符合设计预期（第 4.4 节）。当 CUBIC 流数量较少时，由于队列并非总是满载，Vivace-Latency 发现可以通过降速来降低 RTT，因此吞吐量低于 CUBIC 流。然而，随着 CUBIC 发送端数量增加，它在所有新一代协议中实现了最佳的公平性。在真实互联网上，当竞争 CUBIC 流较少时，Vivace-Latency 是否仍会过于保守？只有大规模部署经验才能给出确切答案，但我们在第 5.5.2 节的真实世界实验强烈指向积极的结果。

在所有被测协议中，BBR 的 TCP 友好性最差。在 [1, 8] 中，BBR 的 TCP 友好性曾被认为令人满意，但该结论仅基于大缓冲区（2 BDP）下 1 条 BBR 流与 1 条 CUBIC 流竞争的场景。我们成功复现了这一特定结果（图 10 中 4 Mbps / 30 KB (2 BDP) BBR 曲线最左侧的点）。然而，我们发现随着加入更多 CUBIC 流，BBR 变得越来越具侵略性：它实际上将所有竞争的 CUBIC 流视为一个整体“束”，其吞吐量比值随 CUBIC 流数量线性增长，直至约 16 条流。因此，在存在多条竞争 CUBIC 流的实际场景中，BBR 可能非常不友好。

尽管 Allegro 和 Vivace-Loss 都是基于丢包的协议，但 Vivace 在面对竞争 TCP 流时反应敏捷得多，尤其是在浅缓冲区网络下：其吞吐量比值收敛在 2.5，而 Allegro 高达 8。此外，虽然在并发流较少时 Vivace-Loss 占优于 CUBIC，但其最终收敛的吞吐量比值（在 2 BDP 下约为 5）不到 BBR 的一半。总之，尽管完美的 TCP 友好性在本质上极具挑战，我们相信 Vivace 提供了一条可行的实际部署路径。

### 5.4 灵活的收敛均衡 {#flexible-convergence-equilibrium}

凭借独特的效用函数框架（第 3.3 节），Vivace 释放了灵活且可集中控制的潜力。为了通过实验验证这一能力，我们在一条带宽 100 Mbps、RTT 30 ms 的链路上运行两条竞争流，并在第 60 秒、120 秒和 180 秒通过修改它们的效用函数来动态调控两者的带宽份额（原文图 11）。实际发送速率紧密追踪理想分配值。此处仅用于展示 Vivace 的基础能力，基于该能力构建完整系统的工作留待未来研究。

### 5.5 真实世界中的收益 {#benefits-in-the-real-world}

除上述受控网络中的传输层实验外，我们还测试了视频流应用以及真实公网环境下的性能。

#### 5.5.1 视频流应用 {#video-streaming}

我们实现了一个透明代理，使 RTSP-over-TCP 流量从 OpenRTSP [4] 客户端经传统 TCP 连接到达客户端代理，再通过可配置的传输协议跨越瓶颈链路到达服务端代理，最后经第二条传统 TCP 连接到达 OpenRTSP 服务器；反向流量采用同样代理方式。我们比较了 Vivace-Latency、Allegro-Latency、BBR 和 TCP CUBIC 下的视频缓冲率（buffering ratio）[10]，即缓冲耗时占总流媒体会话时间的比例。我们在 Emulab 中测试了四段 4K 视频，平均码率需求分别为 15 Mbps、30 Mbps、50 Mbps 和 95 Mbps。

我们首先在 RTT 每 5 秒于 10 ms 至 100 ms 之间均匀随机变化的条件下评估缓冲率。链路缓冲区设为 300 KB，随机丢包率为 0.01%，网络带宽至少比所请求视频所需码率高出 10%。如图 12(a) 所示，Vivace-Latency 的平均缓冲率始终低于 8%，与 Allegro-Latency 相当，相比 BBR 和 CUBIC 分别降低了至少 86% 和 90%。

<figure markdown>
  ![Vivace 在视频流应用与真实互联网中的性能收益](../assets/pcc-vivace-online-learning-cc/fig12-real-world.png){ loading=lazy }
  <figcaption><strong>图 12：</strong>应用层与真实互联网环境中的性能收益：（a）变化延迟下的视频流；（b）多流视频流；（c）从家庭网络到 AWS 的吞吐量。</figcaption>
</figure>

为展示 Vivace 稳定收敛在应用层带来的收益，我们设置了三对客户端-服务器并发视频流，共享一条缓冲区 75 KB、RTT 100 ms、随机丢包率 0.01% 且总带宽足以满足三路流的瓶颈链路。如图 12(b) 所示，Vivace-Latency 分别优于 Allegro-Latency、BBR 和 CUBIC 至少 48%、57% 和 80%。我们将 Allegro-Latency 的性能退化归因于其较差的延迟感知与响应能力，而 BBR 的劣势则源于其流间较高的吞吐量方差。

#### 5.5.2 真实公网环境 {#the-wild-internet}

最后，我们在真实公网（wild Internet）中评估 Vivace 的实际性能。我们在 3 个不同的家庭 WiFi 网络中部署发送端，在 14 个 Amazon Web Services（AWS）站点部署接收端，共构成 42 组发送端-接收端链路。[^5] 由于 WiFi 网络的延迟噪声大于有线网络，我们将滤波阈值略微调大至 <i>flt</i><sub>latency</sub> = 0.05，以滤除微小的延迟波动。[^6] 对每个 AWS 站点，我们测试所有协议，并计算五次 100 秒传输的平均吞吐量。

图 12(c) 展示了平均吞吐量的累积分布。与受控网络中的结果类似，Vivace-Loss 略优于 Vivace-Latency，且两者均优于 BBR 和 CUBIC。具体而言，Vivace-Loss 的中位吞吐量相比 Allegro、BBR 和 CUBIC 分别提升了 7.2%、18.9% 和 4.0 倍。更重要的是，尽管存在对 TCP 过于友好的潜在风险，Vivace-Latency 的中位吞吐量仍比 BBR 和 CUBIC 分别高出 11.6% 和 3.7 倍——也就是说，CUBIC 流根本无法有效利用可用带宽。这有力地验证了 Vivace 提供了一条可行的部署路径，尽管更大规模的评估仍然必要；特别是需要更充分的测量来回答 Vivace 在真实世界流量模式下的表现 [28]。

Vivace-Loss 与 Allegro 之间差异的根源在于 Allegro 对网络条件变化（如可用带宽下降或拥塞引发的丢包）响应迟缓。因此，Allegro 虽偶尔（仅在第 90 百分位之后）能获得更高吞吐量，但会承受更高的丢包率，且往往表现出比 Vivace 更具侵略性的行为。

## 6 相关工作 {#related-work}

前文已经讨论了 Remy，并与多种 TCP 变体、PCC Allegro 和 BBR 进行了对比。下面我们将 Vivace 置于其他相关工作的脉络中加以定位。

**网内反馈。**一类协议通过提供显式的网内反馈（例如可用带宽和 ECN）来辅助做出更明智的决策 [5, 7, 20]。这些协议性能良好，但已被证明很难在数据中心之外广泛部署，因为它们要求协同修改协议与网络设备。相比之下，Vivace 兼容 TCP 报文格式，仅需在发送端部署，因此易于落地。

**面向特定场景的拥塞控制。**另一类近期工作针对 TCP 在特定网络场景（如 LTE 网络 [32, 36] 或数据中心网络 [5, 24, 33]）中的糟糕表现，利用特定网络行为模型的独特洞见、专用工具或来自接收端的显式反馈加以改进。其中部分工作也脱离了 TCP 硬编码的控制机制而更接近 BBR；例如，TIMELY [24] 与 Vivace 类似，采用 RTT 梯度作为控制信号，但它仍使用硬编码的速率控制算法，将事件映射到固定反应（例如使用固定阈值和步长）。这类协议能带来显著性能收益，但仅面向非常特定的环境；其中一些还需要修改通信两端 [32]，给实际部署带来挑战。

**短流优化。**部分拥塞控制协议致力于优化极短流的性能 [22, 25]。这类工作与 Vivace 形成互补：短流优化在很多情况下属于“开环”问题（即在几乎没有反馈的最初几个 RTT 内尽可能多地传输数据），而 Vivace 面向数据传输的“闭环”阶段（即传输时间足够长、能够收集有意义反馈的阶段）。事实上，Vivace 完全可以采用 [22, 25] 作为其启动阶段，以替代慢启动。

## 7 结论 {#conclusion}

我们提出了 Vivace，一种基于在线优化理论的拥塞控制架构。Vivace 将新颖的延迟感知效用函数框架与基于梯度上升的在线学习速率控制相结合，实现了可证明的快速收敛与公平性保证。大量实验表明，Vivace 在吞吐量、延迟、收敛速度、响应性、TCP 友好性等方面均显著超越现有最先进方案。Vivace 仅需修改发送端，因而易于部署。关于通过 Vivace 简洁接口实现集中式资源分配的研究问题，以及将 Vivace 集成至 Pantheon [35] 等综合仿真平台和 QUIC [21]、Linux 内核等生产系统中的工作，我们留待未来继续探索。

## 致谢 {#acknowledgements}

我们感谢我们的论文指导人（shepherd）Alex Snoeren 以及各位审稿人提供的宝贵意见，同时感谢 Google 和华为对 PCC 项目的持续支持。

## 参考文献 {#references}

- [1] BBR talk in IETF 97. `www.ietf.org/proceedings/97/slides/slides-97-iccrg-bbr-congestion-control-01.pdf`.
- [2] Full Proof of Theorems. `http://www.ttmeng.net/pubs/vivace_proof.pdf`.
- [3] Linux net-next. `https://kernel.googlesource.com/pub/scm/linux/kernel/git/davem/net-next.git/+/v4.10`.
- [4] OpenRTSP. `http://www.live555.com/openRTSP/`.
- [5] Alizadeh, M., Greenberg, A., Maltz, D., Padhye, J., Patel, P., Prabhakar, B., Sengupta, S., and Sridharan, M. Data center TCP. *Proc. of ACM SIGCOMM* (September 2010).
- [6] Brakmo, L., Lawrence, S., O'Malley, S., and Peterson, L. TCP Vegas: New techniques for congestion detection and avoidance. *Proc. of ACM SIGCOMM* (1994).
- [7] Caesar, M., Caldwell, D., Feamster, N., Rexford, J., Shaikh, A., and van der Merwe, K. Design and implementation of a routing control platform. *Proc. of NSDI* (April 2005).
- [8] Cardwell, N., Cheng, Y., Gunn, C., Yeganeh, S., and Jacobson, V. BBR: Congestion-based congestion control. *Queue*, 14(5):50, 2016.
- [9] Chowdhury, M., Zhong, Y., and Stoica, I. Efficient coflow scheduling with Varys.
- [10] Dobrian, F., Sekar, V., Awan, A., Stoica, I., Joseph, D., Ganjam, A., Zhan, J., and Zhang, H. Understanding the impact of video quality on user engagement. *Proc. of ACM SIGCOMM* (August 2011).
- [11] Dong, M., Li, Q., Zarchy, D., Godfrey, P. B., and Schapira, M. PCC: Re-architecting Congestion Control for Consistent High Performance. *Proc. of NSDI* (March 2015).
- [12] Even-Dar, M. E., Mansour, Y., and Nadav, U. On the convergence of regret minimization dynamics in concave games. *Proc. of ACM Symposium on Theory of Computing* (2009).
- [13] Ghobadi, M., Yeganeh, S., and Ganjali, Y. Rethinking end-to-end congestion control in software-defined networks. *Proc. of HotNets* (November 2012).
- [14] Gu, Y. UDT: A high performance data transport protocol. University of Illinois at Chicago, 2005.
- [15] Ha, S., Rhee, I., and Xu, L. CUBIC: A new TCP-friendly high-speed TCP variant. *ACM SIGOPS Operating Systems Review* (2008).
- [16] Hazan, E. Introduction to online convex optimization. `http://ocobook.cs.princeton.edu/OCObook.pdf`.
- [17] Hong, C., Kandula, S., Mahajan, R., Zhang, M., Gill, V., Nanduri, M., and Wattenhofer, R. Achieving high utilization with software-driven WAN. *Proc. of ACM SIGCOMM* (August 2013).
- [18] Jain, S., Kumar, A., Mandal, S., Ong, J., Poutievski, L., Singh, A., Venkata, S., Wanderer, J., Zhou, J., and Zhu, M. B4: Experience with a globally-deployed software defined WAN. *ACM Computer Communication Review* (September 2013).
- [19] Jiang, J., Sun, S., Sekar, V., and Zhang, H. Pytheas: Enabling data-driven quality of experience optimization using group-based exploration-exploitation. *Proc. of NSDI* (March 2017).
- [20] Katabi, D., Handley, M., and Rohrs, C. Congestion control for high bandwidth-delay product networks. *Proc. of ACM SIGCOMM* (August 2002).
- [21] Langley, A., Riddoch, A., Wilk, A., Vicente, A., Krasic, C., Zhang, D., Yang, F., Kouranov, F., Swett, I., Iyengar, J., et al. The QUIC transport protocol: Design and Internet-scale deployment. In *Proceedings of the Conference of the ACM Special Interest Group on Data Communication (SIGCOMM)*, pp. 183–196, ACM, 2017.
- [22] Li, Q., Dong, M., and Godfrey, P. Halfback: Running short flows quickly and safely. *Proc. of CoNEXT* (November 2015).
- [23] Liu, S., Başar, T., and Srikant, R. TCP-Illinois: A loss-and delay-based congestion control algorithm for high-speed networks. *Performance Evaluation* (2008).
- [24] Mittal, R., Lam, V. T., Dukkipati, N., Blem, E. R., Wassel, H. M. G., Ghobadi, M., Vahdat, A., Wang, Y., Wetherall, D., and Zats, D. TIMELY: RTT-based congestion control for the datacenter. In *Proceedings of the 2015 ACM Conference on Special Interest Group on Data Communication (SIGCOMM 2015)*, pp. 537–550, ACM, 2015.
- [25] Mittal, R., Sherry, J., Ratnasamy, S., and Shenker, S. Recursively cautious congestion control. *Proc. of NSDI* (March 2014).
- [26] Netravali, R., Sivaraman, A., Das, S., Goyal, A., Winstein, K., Mickens, J., and Balakrishnan, H. Mahimahi: Accurate record-and-replay for HTTP. *Proc. USENIX ATC* (August 2015).
- [27] Sivaraman, A., Winstein, K., Thaker, P., and Balakrishnan, H. An experimental study of the learnability of congestion control. *Proc. of ACM SIGCOMM* (August 2014).
- [28] Sun, Y., Yin, X., Jiang, J., Sekar, V., Lin, F., Wang, N., Liu, T., and Sinopoli, B. CS2P: Improving video bitrate selection and adaptation with data-driven throughput prediction. *Proc. of ACM SIGCOMM* (August 2016).
- [29] Wei, D., Jin, C., Low, S., and Hegde, S. FAST TCP: motivation, architecture, algorithms, performance. *IEEE/ACM Transactions on Networking* (2006).
- [30] White, B., Lepreau, J., Stoller, L., Ricci, R., Guruprasad, G., Newbold, M., Hibler, M., Barb, C., and Joglekar, A. An integrated experimental environment for distributed systems and networks. *Proc. of OSDI* (December 2002).
- [31] Winstein, K. and Balakrishnan, H. TCP ex Machina: computer-generated congestion control. *Proc. of ACM SIGCOMM* (August 2013).
- [32] Winstein, K., Sivaraman, A., and Balakrishnan, H. Stochastic forecasts achieve high throughput and low delay over cellular networks. *Proc. of NSDI* (March 2013).
- [33] Wu, H., Feng, Z., Guo, C., and Zhang, Y. ICTCP: Incast congestion control for TCP in data center networks. *Proc. of CoNEXT* (November 2010).
- [34] Xie, X., Zhang, X., Kumar, S., and Li, L. E. piStream: Physical layer informed adaptive video streaming over LTE. In *MobiCom* (2015).
- [35] Yan, F. Y., Ma, J., Hill, G., Raghavan, D., Wahby, R. S., Levis, P., and Winstein, K. Pantheon: the training ground for internet congestion-control research, 2018.
- [36] Zaki, Y., Pötsch, T., Chen, J., Subramanian, L., and Görg, C. Adaptive congestion control for unpredictable cellular networks. *Proc. of ACM SIGCOMM* (August 2015).
- [37] Zinkevich, M. Online convex programming and generalized infinitesimal gradient ascent. In *ICML*, pp. 928–936, AAAI Press, 2003.

## 脚注 {#footnotes}

[^1]: 我们的定理要求 <i>t</i> &lt; 1，但 <i>t</i> 可以任意接近 1。

[^2]: 在我们的实验中，二次复核主要在网络条件变化和多流竞争期间触发，它能够降低丢包率而几乎不影响吞吐量——例如，开启二次复核可将 Vivace 收敛后的拥塞丢包率从接近 7% 降至 5%。受篇幅所限，此处省略相关实验结果。

[^3]: 为简洁起见，此处略去了性能与所展示 TCP 变体相近的 TCP Reno 和 Hybla。

[^4]: 尽管 TCP CUBIC 考虑了逐包延迟，但它仍然无法避免严重的缓冲区膨胀，这解释了其较高的延迟膨胀比。

[^5]: 我们仅测试了上行链路，因为虚拟化的 AWS 服务器会影响我们当前用户态基于 UDP 的发包节奏控制（packet pacing）性能。

[^6]: 我们预期在完整实现中，Vivace 能够在观测到高延迟方差时自动调整 <i>flt</i><sub>latency</sub>。
