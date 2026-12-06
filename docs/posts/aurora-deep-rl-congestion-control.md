---
title: 互联网拥塞控制的深度强化学习视角
date: 2026-12-06
slug: aurora-deep-rl-congestion-control
authors:
  - ihsin
categories:
  - 计算机网络
draft: true
---

# 互联网拥塞控制的深度强化学习视角

原文发表于 ICML 2019（Proceedings of the 36th International Conference on Machine Learning, Long Beach, California, PMLR 97, 2019）。本文为中文译文，原文及图表的权利归原权利人所有。

Nathan Jay<sup>*1</sup>、Noga H. Rotman<sup>*2</sup>、P. Brighten Godfrey<sup>1</sup>、Michael Schapira<sup>2</sup>、Aviv Tamar<sup>3</sup>

<sup>*</sup>同等贡献；<sup>1</sup>伊利诺伊大学厄巴纳-香槟分校（University of Illinois at Urbana-Champaign）；<sup>2</sup>耶路撒冷希伯来大学（Hebrew University of Jerusalem）；<sup>3</sup>以色列理工学院（Technion）<br>
通信作者：Nathan Jay `<njay2@illinois.edu>`，Noga H. Rotman `<nogar02@cs.huji.ac.il>`

我们提出并研究了深度强化学习（RL）的一个新颖且具时效性的应用领域：互联网拥塞控制。拥塞控制是网络领域的核心任务，旨在调节流量源的数据传输速率以高效利用网络容量；随着视频直播、虚拟现实、物联网等互联网服务的兴起，该问题受到了广泛关注。我们表明，将拥塞控制建模为 RL 能够训练深度网络策略，从而捕捉数据流量和网络条件中的复杂模式，并利用这些模式超越现有最优方法。我们还重点指出了基于 RL 的拥塞控制在实际部署中面临的重大挑战，包括公平性、安全性和泛化能力，这些挑战在传统 RL 形式化框架下并非易事。为了促进进一步研究并便于复现我们的结果，我们基于 OpenAI Gym 接口提出了一套面向 RL 驱动的拥塞控制的测试套件。

<!-- more -->

## 1 引言 {#introduction}

鉴于深度 RL 在现实世界决策中的适用性，它已获得广泛关注，通过推动蛋白质折叠（R.Evans, 2018）等复杂任务以及在围棋等富有挑战性的场景中击败人类专家（Silver et al., 2016）而频频登上头条。我们希望借助这些进展来应对互联网拥塞控制这一关键且紧迫的挑战。

### 1.1 互联网拥塞控制 {#internet-congestion-control}

在当今的互联网中，多个网络用户共同争夺稀缺的通信资源。因此，必须动态调节不同流量源的数据传输速率，以高效利用网络资源并提供良好的用户体验。这一挑战被称为“拥塞控制”，是计算机网络研究与实践的基础问题。事实上，拥塞控制对视频流、IP 语音等互联网服务，以及增强现实与虚拟现实、物联网、边缘计算等新兴互联网服务的用户体验都具有至关重要的影响。

<figure markdown>
  ![多条流量流共享一条链路](../assets/aurora-deep-rl-congestion-control/fig1-shared-link.png){ loading=lazy }
  <figcaption><strong>图 1：</strong>多条流量流共享一条链路。</figcaption>
</figure>

考虑图 1 中的示例，其中描绘了多个连接（也称为“流”）共享一条通信链路。每个连接由一个流量发送端和一个流量接收端组成。发送端向接收端持续发送数据包，并不断从接收端接收针对已发送数据包的反馈，其形式为数据包确认（ACKs）。发送端根据这些反馈来调整其传输速率。发送速率的调整方式由连接两端所采用的拥塞控制协议决定。不同连接之间的相互作用会产生网络动态，这些动态源于各连接的拥塞控制协议、链路容量（带宽），以及链路的缓冲区大小和数据包排队策略——后两者决定了过量流量如何被丢弃以及丢弃谁的流量。

即便是这样一个简单的单链路场景，也充分说明了拥塞控制的复杂性：在其中，不同连接以一种无协调、去中心化的方式选择速率，且通常无法获取关于竞争连接（数量、进入/退出时间、所采用的拥塞控制协议）或网络（链路带宽、缓冲区大小和数据包排队策略）的显式信息。自然地，当流量经由多条链路转发时，这些挑战会进一步加剧，因为网络在规模、链路容量、网络延迟以及连接之间的竞争程度等方面都存在巨大差异。因此，即便经过了三十年的互联网拥塞控制研究，关于什么是“正确”方法的激烈争论依然存在（Schapira & Winstein, 2017）。

### 1.2 RL 引导的拥塞控制的动机 {#motivating-rl-guided-congestion-control}

我们认为，在拥塞控制的背景下研究 RL 在两个方面具有重要意义：（1）提升互联网通信基础设施中这一关键组件的性能，从而有望影响几乎所有对性能敏感的互联网服务的用户体验；以及（2）为 RL 方案提供一个令人兴奋的新“试验场”，该领域提出了源于真实世界的新颖研究挑战。

拥塞控制协议可以被视为将来自接收端的本地感知反馈历史（反映了过去的流量和网络状况）映射到下一个发送速率的选择。我们假设，此类本地历史记录包含有关流量和网络状况模式的信息，通过深度 RL 方法从经验中学习这种映射关系，可以利用这些信息做出更好的速率选择。这一假设源于深度学习近期在图像、语音和游戏等多个领域提取有用特征方面取得的成功。

为了说明 RL 方案可以学习的模式类型，请考虑以下两个示例：

**区分非拥塞丢包与拥塞导致的丢包。**数据包丢失可能预示着不同的现象（Dong et al., 2015; Cardwell et al., 2016; Dong et al., 2018）；其中一些可能是由拥塞引起的，即由超出网络容量所致，而另一些则可能与拥塞无关，例如由于移动基站之间的切换所致。当今主流拥塞控制协议——传输控制协议（TCP）的一个众所周知的缺陷是其天生无法区分这两种形式的数据包丢失，这可能导致极为次优的速率选择（Dong et al., 2015）。

<figure markdown>
  ![在存在 1% 随机丢包的 30 Mbps 链路上，TCP CUBIC 与基于 RL 的协议在 25 秒内的吞吐量轨迹](../assets/aurora-deep-rl-congestion-control/fig2-random-loss.png){ loading=lazy }
  <figcaption><strong>图 2：</strong>在带宽为 30 Mbps、队列长度为 10 个数据包且存在 1% 随机丢包的链路上，TCP CUBIC 与基于 RL 的协议在 25 秒内的吞吐量轨迹。</figcaption>
</figure>

图 2 绘制了在带宽为 30 Mbps 且 1% 的已发送数据包被随机丢弃的链路上，两种拥塞控制协议的单流吞吐量：作为 Linux 默认协议的 TCP CUBIC（Ha et al., 2008）变体，以及在我们 RL 框架内设计的协议。可以看到，在发生任何丢包时都会将发送速率减半的 TCP CUBIC 未能充分利用链路带宽。相比之下，基于 RL 的协议能够有效区分这两种类型的丢包；它在遇到随机生成的数据包丢失时通常会提高速率，但当丢包是由链路拥塞引起时则不会提高速率，从而避免“过度”超出链路容量。因此，基于 RL 的协议能够保持较高的链路利用率。从直观上看，区分这两种类型的丢包是可行的，因为随机丢包不受发送端行为的影响，而拥塞导致的丢包率会随发送速率的增加而上升。

**适应多变的网络条件。**可用链路容量、丢包率和端到端延迟等网络条件可能高度动态，并随时间发生显著变化（例如在移动/蜂窝网络中，Winstein et al., 2013）。众所周知，TCP 在适应多变网络条件方面表现极差（Dong et al., 2015; Cardwell et al., 2016; Dong et al., 2018; Arun & Balakrishnan, 2018）。

<figure markdown>
  ![在每五秒在 20 Mbps 和 40 Mbps 之间交替变化的链路上，TCP CUBIC 与基于 RL 的协议在 25 秒内的吞吐量轨迹](../assets/aurora-deep-rl-congestion-control/fig3-dynamic-bandwidth.png){ loading=lazy }
  <figcaption><strong>图 3：</strong>在每五秒在 20 Mbps 和 40 Mbps 之间交替变化的链路上，TCP CUBIC 与基于 RL 的协议在 25 秒内的吞吐量轨迹。</figcaption>
</figure>

考虑一条容量每 5 秒在 20 Mbps 和 40 Mbps 之间交替变化（且无随机丢包）的链路上的单个数据流。理想情况下，拥塞控制协议应当改变其发送速率以紧密匹配链路带宽，如图 3 中的黑色虚线所示，从而在不引起拥塞的情况下充分利用容量。如图所示，TCP CUBIC 未能做到这一点。相比之下，在我们 RL 框架内设计的协议非常接近这一理想行为。从直观上看，该协议能够学习到，例如丢包率的突然急剧上升表明可用带宽已大幅下降，而当发送速率超过 20 Mbps 时没有丢包，则表明可用带宽更高（40 Mbps）。

### 1.3 我们的贡献 {#our-contributions}

我们提出了一个基于 RL 的拥塞控制协议设计新框架，该框架扩展了近期提出的面向性能的拥塞控制（PCC）方法（Dong et al., 2015; 2018）。我们讨论了将拥塞控制建模为 RL 任务所面临的挑战。我们还阐述了基于 RL 的拥塞控制方案在实际部署中仍面临的挑战，例如公平性、安全性和泛化性，这些问题在传统的 RL 形式化框架内并非易事。

我们利用该框架设计了 Aurora。Aurora 采用深度 RL（Sutton et al., 1998; Schulman et al., 2015）来生成策略，将观测到的网络统计信息（例如延迟、吞吐量）映射到速率选择。我们的初步评估结果表明，在简单的仿真环境中训练 Aurora，便足以生成在截然不同的网络领域中同样表现优异的拥塞控制策略，其性能可媲美甚至优于近期最先进的手工设计协议。

我们的代码[^1]已开源为一个 OpenAI Gym 环境及配套的测试模块，供 RL 研究人员和从业者用于评估他们的算法。

## 2 互联网拥塞控制的 RL 方法 {#an-rl-approach-to-internet-cc}

接下来，我们将对 RL 进行高层次的概述，并解释如何将拥塞控制建模为一个 RL 任务。

### 2.1 背景：强化学习 {#background-reinforcement-learning}

在 RL 中（Sutton et al., 1998），智能体通过与环境交互来解决序贯决策问题。在每个离散时间步 <i>t</i> ∈ {0, 1, …}，智能体观测环境的（局部可感知的）状态 <i>s</i><sub><i>t</i></sub>，并选择一个动作 <i>a</i><sub><i>t</i></sub>。在下一个时间步 <i>t</i> + 1，智能体观测到一个奖励 <i>r</i><sub><i>t</i></sub>（表示其在时间 <i>t</i> 之后的损失/收益），以及下一个状态 <i>s</i><sub><i>t</i>+1</sub>。[^2]智能体的目标是选择一个将状态映射到动作的策略 <i>π</i>，以最大化期望累积折扣回报 <i>R</i><sub><i>t</i></sub> = 𝔼[∑<sub><i>t</i></sub> <i>γ</i><sup><i>t</i></sup> · <i>r</i><sub><i>t</i></sub>]，其中 <i>γ</i> ∈ [0, 1)。参数 <i>γ</i> 称为折扣因子。对于大规模或连续的状态和动作空间，该问题是难以求解的，而深度 RL 的近期进展采用深度神经网络来近似最优策略 <i>π</i>（Schulman et al., 2015; Silver et al., 2017）。

### 2.2 将拥塞控制建模为 RL {#framing-congestion-control-as-rl}

我们在 RL 框架下将拥塞控制建模为一个序贯决策问题。

**动作为发送速率的变化。**在我们的建模中，智能体是流量的发送端，其动作对应于发送速率的变化。为了形式化这一过程，我们采用了（Dong et al., 2015; 2018）中的监控间隔（MI）概念。时间被划分为连续的间隔。在每个 MI <i>t</i> 的开始，发送端可以调整其发送速率 <i>x</i><sub><i>t</i></sub>，随后该速率在整个 MI 期间保持固定。在尝试了多种方案后，我们选择将动作表示为对当前速率的调整（见第 3.1 节）。[^3]

**状态为网络统计信息的有界历史。**发送端在 MI <i>t</i> 选择速率 <i>x</i><sub><i>t</i></sub> 后，会观测以该速率发送的结果，并根据接收到的数据包确认计算统计向量 <i>v</i><sub><i>t</i></sub>。下面我们将注意力限定在由以下内容组成的统计向量上：（i）延迟梯度（Dong et al., 2018），即延迟对时间的导数；（ii）延迟比（Winstein & Balakrishnan, 2013），即当前 MI 的平均延迟与该连接历史中所有 MI 观测到的最小平均延迟之比；以及（iii）发送比，即已发送数据包数与接收端确认的数据包数之比。

网络在可用带宽、延迟和丢包率方面差异很大。我们之所以选择这些元素来构成统计向量，旨在通过避免那些仅仅由于链路属性差异而在不同连接间产生剧烈变化的统计量（例如以毫秒为单位的实测延迟绝对值），从而提高我们模型的泛化能力。

智能体对下一次速率变化的选择，是从接收端发回的数据包确认中所收集的上述统计向量的固定长度历史的函数。考虑有界长度的历史而非仅仅最新的统计信息，使我们的智能体能够检测网络状况的趋势和变化，并做出更恰当的反应。因此，在时间 <i>t</i> 的状态 <i>s</i><sub><i>t</i></sub> 定义为：

<p style="text-align: center;"><i>s</i><sub><i>t</i></sub> = (<i>v</i><sub><i>t</i>−(<i>k</i>+<i>d</i>)</sub>, …, <i>v</i><sub><i>t</i>−<i>d</i></sub>)</p>

其中 <i>k</i> > 0 为预先设定的常数，<i>d</i> 为一个较小的数值，表示选择发送速率与收集结果之间的延迟。我们将在第 3.3 节中讨论历史长度（即 <i>k</i>）如何影响性能。

**设置奖励。**在特定时间以特定速率发送所产生的奖励，可能取决于具体应用的性能需求；某些应用（例如在线游戏）可能需要极低的延迟，而对于另一些应用（例如大文件传输），高带宽则关键得多；某些服务可能更倾向于低但恒定的带宽（无“抖动”），而另一些服务可能希望获得更高的带宽，并且对带宽波动具有更高的容忍度。我们在第 3.1 节中讨论具体的奖励函数。

动作（速率变化）的影响可能具有非即时后果，例如，以过快的速率发送可能会使缓冲区过载，并导致未来的丢包和延迟。在 RL 中，长远决策通过折扣因子 <i>γ</i> 来刻画。我们在第 3.3 节中讨论 <i>γ</i> 在我们框架中的影响。

### 2.3 其他考虑过的方法 {#other-approaches-considered}

在最终确定本文所提出的方法之前，我们曾考虑过将拥塞控制建模为学习任务的其他形式（最显著的是多臂老虎机问题）以及其他模型架构（包括线性模型）。

我们的结果（见图 5）表明，为了学到合理的策略，折扣因子 <i>γ</i> 不能过低（例如，<i>γ</i> 应至少为 0.5），而较高的折扣因子（<i>γ</i> = 0.99）能够带来快得多的学习速度。这与该任务的序贯特性相吻合，在该任务中，由于链路缓冲区大小有限以及链路占用率增加导致延迟上升等效应，奖励可能会出现延迟。

此外，训练线性模型导致了差得多的性能——甚至明显差于单层神经网络。我们还针对线性模型尝试了简单的随机搜索和爬山算法，（Mania et al., 2018）最近表明这些方法在连续 MuJoCo 任务上表现良好，但在我们的场景中并不具备竞争力。

在我们的实验（第 4 节）中，0.99 的折扣因子带来了快得多的学习速度（尽管最终达到与 0.5 相似的性能——见图 5），这表明来自延迟奖励的更强信号十分重要。

## 3 介绍 Aurora {#introducing-aurora}

在本节中，我们介绍 Aurora：这是一种基于上述建模、用于拥塞控制的 RL 具体实现，取得了最先进的结果。我们的代码可在我们的 GitHub 仓库中获取。

### 3.1 架构 {#architecture}

**RL 输入与输出。**我们选择根据第 2 节中讨论的统计向量，按照下式将智能体的输出映射为发送速率 <i>x</i><sub><i>t</i>−1</sub> 的变化：

<p style="text-align: center;">当 <i>a</i><sub><i>t</i></sub> ≥ 0 时，<i>x</i><sub><i>t</i></sub> = <i>x</i><sub><i>t</i>−1</sub> · (1 + <i>α</i><i>a</i><sub><i>t</i></sub>)；当 <i>a</i><sub><i>t</i></sub> &lt; 0 时，<i>x</i><sub><i>t</i></sub> = <i>x</i><sub><i>t</i>−1</sub> / (1 − <i>α</i><i>a</i><sub><i>t</i></sub>)</p>

其中 <i>α</i> 是用于抑制振荡的缩放因子（我们取 <i>α</i> = 0.025）。

**神经网络。**神经网络架构差异很大，且学界正以惊人的速度提出新架构，因此选择最优架构是不切实际的。然而，我们表明，即使是一个简单的架构，即小型全连接神经网络，也能产生良好的结果。我们测试了隐藏层数量和每层神经元数量的多种组合，最终选择了由 32 → 16 个神经元和 tanh 非线性激活函数组成的双隐藏层架构。在对每种备选架构分别训练三个副本后，该架构产生了最高的平均训练奖励，并在整个评估过程中展现出优异的性能（见第 4 节）。

**奖励函数。**我们使用一个线性奖励函数来训练 Aurora，该函数奖励吞吐量，同时惩罚丢包和延迟。最先进的 PCC-Vivace（Dong et al., 2018）和 Copa（Arun & Balakrishnan, 2018）试图优化包含这些分量不同指数与对数形式的奖励函数，但它们具有相似的目标（高吞吐量、低延迟，其中 PCC-Vivace 也对丢包进行惩罚）。我们改用以下线性函数：

<p style="text-align: center;">10 × throughput − 1000 × latency − 2000 × loss</p>

其中 `throughput` 以每秒数据包数为单位，`latency` 以秒为单位，`loss` 是所有已发送但未被确认的数据包所占的比例。选择各因子的缩放比例是为了迫使模型在我们选定的训练参数下平衡吞吐量与延迟。在第 4 节中，我们讨论了其他算法的目标函数（或其缺失情况），并在其中展示了 Aurora 的吞吐量-延迟权衡。

### 3.2 训练 {#training}

我们在第 5 节详细描述的开源 Gym 环境中训练我们的智能体。该环境模拟具有一系列参数的网络链路。我们的模型使用 PPO 算法（Schulman et al., 2017）进行训练，其实现来自 `stable-baselines` Python 包（基于 Dhariwal et al., 2017）。

### 3.3 参数选择 {#parameter-selection}

尽管有许多参数会影响最终模型的质量，但我们接下来讨论两个重要的参数选择：历史长度和折扣因子。

**历史长度。**历史长度为 <i>k</i> 意味着智能体基于最近 <i>k</i> 个 MI 的数据做出决策。直观上，由于提供了额外信息，增加历史长度应当能提升性能。我们训练了 <i>k</i> 从 1 到 10 个 MI 不等的模型。图 4 展示了这些模型的训练奖励。最终，<i>k</i> = 2 的模型与 <i>k</i> = 10 的模型表现相当，但仅包含单个历史记录的模型无法在我们选定的训练回合数内学到同等水平的策略。

*图 4：不同历史长度取值（k = 1、2、3、5、10）下智能体的训练奖励。各曲线为三个模型的平滑平均值。*

**折扣因子。**我们考察了三个不同的 <i>γ</i> 取值，并确定 <i>γ</i> = 0.99 能够迅速取得最佳结果，而 <i>γ</i> = 0.50 最终也能学到合理的策略，<i>γ</i> = 0.00 则未能学到有用的策略。考虑到采取动作与观测到奖励之间存在间隔，这一结果符合直觉。图 5 展示了这些趋势。

*图 5：不同 γ 取值（0.00、0.50、0.99）下智能体的训练奖励。每条曲线均为三个模型的平滑平均值。γ = 0.00 对应的曲线提前终止，因为其训练超出了预算时间。*

## 4 评估 {#evaluation}

我们的训练框架采用了一种简单的仿真，在参数各异的网络链路上模拟单一流量源。然而，我们的测试套件远远超出了这一范围——包括超出训练取值范围的链路参数、与训练中纯静态链路相对的动态链路，以及在模拟而非仿真环境中进行评估。具体而言，我们使用标准网络研究工具（Mininet（Fontes et al., 2015）和 Pantheon（Yan et al., 2018））在多种多样的网络场景下测试所训练模型的性能与鲁棒性，并与最先进的拥塞控制协议进行对比。

### 4.1 鲁棒性 {#robustness}

图 6 展示了当带宽、延迟、队列大小和随机丢包率在远超训练条件的范围内变化时，我们模型的表现。Pantheon 项目表明，改变这四个链路参数足以模拟各种现实世界中的网络条件。（Pantheon 还包含第五个参数，可将队列行为设置为固定服务时间或指数分布服务时间，以更好地模拟移动 LTE 链路；该参数在 Mininet 中不可用。）我们在单条链路上使用单个发送端将每项测试运行两分钟。在每项测试中，我们将模型结果与 TCP CUBIC（当前拥塞控制的标准协议）以及 PCC-Vivace（Dong et al., 2018，一种鲁棒的最先进算法）进行比较。我们的补充材料中包含与其他几种最先进算法的对比。除非另有说明，Mininet 链路均配置为 30 Mbps 容量、30 ms 延迟、1000 个数据包的队列大小以及 0% 随机丢包率。

**带宽敏感性。**我们的模型是在带宽介于 1.2 Mbps 至 6 Mbps 之间的链路上训练的，但任何合理的拥塞控制都应在更宽的范围内运行。在图 6a 中，我们展示了 Aurora 在 1 Mbps 至 128 Mbps 之间表现良好，超出了其训练环境的 20× 以上。我们从标准链路配置出发，为每次测试设置不同的带宽，范围从 1 到 128 Mbps。我们的模型在所有容量下都实现了近乎完美的链路利用率，延迟远低于 TCP，并与 PCC-Vivace 相当。

**延迟敏感性。**我们训练 Aurora 时采用的链路延迟在 50 ms 至 500 ms 之间变化，但许多互联网连接的延迟预计远低于（且很少高于）这一范围。为了测试模型在不同延迟链路上的鲁棒性，我们将延迟在 1 ms 至 512 ms 之间变化。Aurora 在 1 ms 延迟下表现不佳，因为我们的模拟环境包含真实的数据包处理过程，该过程会给延迟引入约 1 ms 量级的噪声，而这种噪声在训练中并不存在。

**队列敏感性。**Aurora 是在队列大小介于 2 至 2981 个数据包之间的链路上训练的。在这组测试中，我们将队列大小在 1 至 10,000 个数据包之间变化。图 6c 显示，我们的模型在所有队列大小下都具有与 PCC-Vivace 相当的吞吐量，并且在该范围内相比 TCP CUBIC 带来了显著的吞吐量提升。

**丢包敏感性。**我们训练 Aurora 时采用的随机丢包概率在 0% 至 5% 之间变化。这一范围已经涵盖了大多数互联网流量预期出现的全部情况，但我们测试了高达 8% 的随机丢包概率，以探索模型的鲁棒性。在这项测试中，相比另外两种算法，Aurora 能够在更高的丢包率下提供接近链路容量的吞吐量。

*图 6：在单条链路上的测试，展示了模型对（a）带宽、（b）延迟、（c）缓冲区大小和（d）丢包率变化的敏感性。图中显示了随着相关参数变化时的吞吐量和自致延迟。在上方图表中，数值越高越好；在下方图表中，数值越低越好。*

**动态链路。**某些网络链路（尤其是移动链路）具有可变的容量，该容量可能取决于实时信号强度的变化，无论这种变化是由干扰、距离还是周围环境引起的。链路容量的确切动态特性差异很大，因此我们考察一个简化的情形。在这一场景中，我们考虑一条每隔五秒其容量就会变化为一个新选定值的链路，该值在 16 Mbps 到 32 Mbps 之间均匀随机分布。我们让 Aurora 以及五种基线方案在该动态链路设置上至少运行五次，每次运行两分钟。

图 7 表明，正如预期的那样，这些方案在延迟与吞吐量之间具有不同的权衡点。TCP CUBIC 以显著更高的延迟以及在广泛网络环境中已有充分记载的糟糕性能为代价，实现了高吞吐量（参见 Dong et al., 2015 及其参考文献）。Aurora 实现了几乎与 BBR（Cardwell et al., 2016）相当的吞吐量，但延迟显著更优。近期的设计一直致力于实现更低的延迟，以更好地支持小型网页查询、实时视频和游戏等应用。在较低延迟的方案中，Aurora 在平均水平上比 PCC-Vivace 实现了更高的吞吐量和更低的延迟，并且与 RemyCC（Winstein & Balakrishnan, 2013）相比在平均延迟相近的情况下实现了更高的吞吐量，这使得它在这些动态链路上更具优势。最后，Aurora 的性能接近 Copa，其吞吐量高出 4.2%，延迟则差 16%。

*图 7：在具有 32 ms 基础延迟、500 个数据包队列且无随机丢包的动态链路上的平均吞吐量和延迟。*

### 4.2 评估总结 {#evaluation-summary}

我们的评估结果证明了两个关键结论。首先，Aurora 对其训练范围之外的环境具有令人惊讶的鲁棒性。其次，Aurora 的性能可与最先进的拥塞控制方案（BBR、PCC-Vivace、RemyCC 和 Copa）相媲美，甚至更胜一筹。这表明，将深度 RL 应用于拥塞控制，即使采用相当简单的神经网络架构并进行相当有限的训练，也有潜力超越精心手工设计的协议。

## 5 用于 RL 拥塞控制的测试平台 {#testbed-for-rl-congestion-control}

<figure markdown>
  ![基于 OpenAI Gym 环境实现的自定义训练框架高层视图](../assets/aurora-deep-rl-congestion-control/fig8-gym-framework.png){ loading=lazy }
  <figcaption><strong>图 8：</strong>我们自定义训练框架的高层视图，该框架实现为一个 OpenAI Gym 环境。通过在运行期间随机化链路属性，它提供了多样化的训练场景。</figcaption>
</figure>

现有的网络模拟器包含网络的复杂方面，包括可达性、路由、数据包头部解析以及许多其他因素，这些因素可能对其他领域有用，但与拥塞控制无关。这些额外特性会使拥塞控制算法的训练过程变得复杂且缓慢。为了训练 Aurora，我们实现了一种新型仿真器，能够逼真地模拟具有各种特征的互联网链路。该仿真器足够精确，使得在其中训练的模型在第 4 节使用的模拟环境中表现良好；该模拟环境使用标准网络工具，通过真实的 Linux 协议栈在虚拟网络接口之间发送真实数据包。

为了以最标准且最易于使用的方式向机器学习社区开放我们的互联网拥塞控制环境，我们基于自研仿真器提供了一个 OpenAI Gym 环境，其全部代码库仅有几百行纯 Python 代码。本节介绍基本设计以及我们用于构建简单仿真网络的三种抽象（链路、数据包和发送端）。关于该环境的完整说明、源代码和文档，请参阅我们的 GitHub 仓库。

| 带宽 | 延迟 | 队列大小 | 丢包率 |
| --- | --- | --- | --- |
| 100–500 pps | 50–500 ms | 2–2981 个数据包 | 0–5% |

*表 1：训练框架变量的取值范围，除队列大小的对数采用均匀随机抽样外，其余所有变量均采用均匀随机抽样。*

### 5.1 链路 {#links}

我们将链路仿真为具有 Pantheon 中所确定的四个关键参数的 FIFO 队列：带宽、延迟、随机丢包率和队列大小，每个参数的作用均与真实计算机网络中相同。表 1 给出了我们示例配置中这些参数的取值范围。

### 5.2 数据包 {#packets}

数据包通常包含网络通信的所有路由信息和实际数据，但我们并不关心数据本身，而且我们的路由也大大简化了。对我们而言，一个数据包只是一个元组 `<sender, latency, is_dropped>`。其中，`sender` 指示路由，`latency` 指示当确认信息返回时发送端将观测到的延迟，而 `is_dropped` 指示是否应当返回确认信息。

### 5.3 发送端 {#senders}

发送端是我们网络中的智能体，每个发送端都具有速率、路由以及观测值列表。发送端的速率决定了数据包在其路由（即数据和确认信息所经过的一系列链路）上的发送速度。该路由在网络创建时即固定不变，这一设定较为符合现实情况，因为互联网路由的变化速度比拥塞控制决策的制定速度慢几个数量级。随后，发送端生成观测值并将其提供给我们的机器学习智能体。图 8 列出了发送端所生成的观测值，这些观测值经过挑选，包含了此前拥塞控制算法中所使用的有意义的数值（Winstein & Balakrishnan, 2013; Dong et al., 2018）。

在我们的环境中，使用这三种对象构建一个完整的网络非常直接。本文中的示例 Gym 环境仅使用了两条 `Link`（可类比为街道的两条车道）和一个 `Sender` 对象。这些链路按照表 1 中给出的范围，以有界随机值初始化带宽、延迟、队列大小和丢包率。`Sender` 被赋予介于链路带宽 30% 至 150% 之间的初始发送速率，并开始执行动作。

## 6 遗留挑战 {#open-challenges}

我们在第 4 节中的结果表明，深度 RL 确实能够学习到有用的拥塞控制策略，并且与专用拥塞控制算法相比具有竞争力。在这些令人鼓舞的结果之外，我们还讨论了拥塞控制问题中若干尚未由我们的 RL 建模直接解决、但对未来研究至关重要的方面。我们希望我们的 OpenAI Gym 环境能够鼓励沿着这些方向开展研究。

### 6.1 公平性 {#fairness}

在互联网上，许多不同的拥塞控制协议相互交互，而我们的协议在某些场景下有很大概率表现出不公平行为（我们既没有采用 Remy 中的全局优化（Winstein & Balakrishnan, 2013），也没有采用（Dong et al., 2015; 2018）中的博弈论均衡分析）。然而，我们的智能体可能对传统 TCP 并不友好。更糟糕的是，如果它在与 TCP 竞争的环境中进行训练，它可能会学会偶尔引发丢包，仅仅是为了迫使 TCP 退避并释放网络容量。我们的 RL 智能体能否被训练成与其他协议（TCP、PCC、BBR、Copa）“和谐共处”？

### 6.2 多目标 {#multiple-objectives}

如前所述，拥塞控制的目标是一个存在争议的话题，用户可能偏好在最小化延迟、最大化吞吐量以及其他性能指标之间做出不同的权衡。多目标 RL（Vamplew et al., 2011）是一种用于处理不同奖励因素之间权衡的框架，原则上可以应用于此处。然而，我们尚未了解到近期有朝此方向展开的深度 RL 研究。

### 6.3 泛化能力与对网络变化的适应性 {#generalization-and-adaptation}

我们的结果是在特定网络条件下训练 Aurora 后获得的，并且我们表明，我们对训练网络条件的选择产生了一种在广泛测试条件下表现良好的拥塞控制策略。尽管这些实验结果令人鼓舞，但 RL 中的泛化（即迁移）问题仍是一个活跃的研究领域（Tamar et al., 2016; Barreto et al., 2017; Narasimhan et al., 2017; Higgins et al., 2017），而在训练域之外进行测试时为拥塞控制策略的性能提供保证，对于其在实际中的应用将具有重要价值。

检测网络条件的变化本身就是一个有趣的挑战，并且可以为安全采用 RL 训练的策略提供另一个方向。例如，如果我们能够检测到网络条件何时与训练条件存在较大差异，就可以回退到某种专用的拥塞控制协议。该问题是新颖性检测（Schölkopf et al., 2000）的一个实例，原则上可以在此处采用基于深度网络的现代方法（Zenati et al., 2018; Mandelbaum & Weinshall, 2017）。

另一种方法是将策略持续适应于观测到的网络条件。近期关于 meta-RL 的方法（Finn et al., 2017; Duan et al., 2016）有可能用于训练能够快速适应网络变化的策略。

## 7 相关工作 {#related-work}

**RL 在高度专业化场景中的应用。**过去的多项研究将 RL 应用于高度专业化的领域。研究人员针对异步传输模式（ATM）网络提出了 RL 模型（Tarraf et al., 1995; Shaio et al., 2005）；这些研究早于深度 RL 出现，使用的是浅层神经网络（NN）。此外，这些研究是专门为 ATM（一种曾被提出用于替代当今广泛使用的互联网协议的方案）量身定制的；例如，（Tarraf et al., 1995）需要使用 ATM 复用器缓冲区中的信元数量来衡量拥塞。

（Hwang et al., 2005）采用 RL 来改进多媒体网络的拥塞控制。这项研究同样早于深度 RL，并且利用核心网络中利用率直接可见的协同路由器来达到全局均衡；相比之下，我们的目标是广泛部署的传输层拥塞控制场景，其中发送端仅凭有限的信息独立行动。

近期有两项研究将 Q-learning（Watkins & Dayan, 1992）应用于特定领域：（Li et al., 2016）针对内存受限的物联网设备优化了 TCP，而（Silva et al., 2016）将 Q-learning 应用于延迟和中断容忍网络（DTN），这类网络适用于缺乏持续端到端连接的场景（例如星际网络），并不符合互联网传输的常见情况。

（Ruffy, 2018）将深度 RL 应用于数据中心中的拥塞控制，并提供了一个 OpenAI Gym 环境，用于在该场景下对基于 RL 的拥塞控制进行基准测试。与每个发送端独立行动的互联网拥塞控制不同，由于数据中心由单一组织管理，（Ruffy, 2018）可以利用网络的全局可见性来优化全网范围的奖励函数。

**非深度 RL 在互联网拥塞控制中的应用。**（Kong et al., 2018）提出了一种基于 TCP 框架的 RL 求解器。与我们的工作不同，（Kong et al., 2018）采用了一种较为陈旧的 RL 算法（SARSA，Sutton et al., 1998），而非深度 RL。此外，其动作空间和可能的奖励值数量都极其有限（大小均为 4），极大地限制了模型学习模式并对模式做出反应的能力。最后，该 RL 方案仅与 1999 年的一个 TCP 变体（即 TCP NewReno，Floyd & Henderson, 1999）以及（Li et al., 2016）中的 Q-learning 方案进行了比较。

**基于网络显式假设的拥塞控制离线优化。**Remy（Winstein & Balakrishnan, 2013）是一个用于互联网拥塞控制的离线优化框架。Remy 将关于网络的显式假设（例如指定的链路带宽范围、竞争连接数量等）以及一个优化目标作为输入。然后，Remy 生成网络的随机模型，并计算出一个相对于该模型近似最优的拥塞控制协议。因此，与 RL 不同，Remy 并不学习对流量和网络条件中的模式做出反应，而是依赖人为指定的假设。当普遍的流量/网络条件偏离 Remy 的输入假设时，这可能会导致性能下降。

**通过在线学习（多臂老虎机）实现拥塞控制。**PCC（Dong et al., 2015; 2018）采用在线学习技术来指导拥塞控制。虽然这提供了有价值的最坏情况保证（即无悔，no regret），但与 Aurora 不同，它并不学习普遍的网络规律并据此调整速率。因此，尽管 PCC 确实提供了鲁棒性，但它不会针对所经历的网络条件进行定制，并且我们的评估表明，在某些场景下，我们的方法提供了更高的性能。

## 8 结论与未来工作 {#conclusion-and-future-work}

我们提出了 Aurora，一种由深度 RL 驱动的拥塞控制协议。我们的评估结果表明，即使在训练相当有限的情况下，Aurora 也具有与当前最先进方法相媲美的竞争力。我们强调了为简化此类方案在实际中的采用而应解决的关键挑战。在未来的工作中，我们计划扩展我们的仿真软件，以纳入真实的辅助数据并支持多智能体决策。为了促进关于深度 RL 引导的拥塞控制的进一步研究，我们开源了我们的代码以及一个基于 OpenAI Gym 接口的测试套件。

## 致谢 {#acknowledgements}

我们感谢华为对我们拥塞控制研究的持续支持。第四作者得到了以色列科学基金会（ISF）的支持。

## 参考文献 {#references}

- Arun, V. and Balakrishnan, H. Copa: Practical delay-based congestion control for the internet. In *15th USENIX Symposium on Networked Systems Design and Implementation (NSDI 18)*. USENIX Association, 2018.
- Barreto, A., Dabney, W., Munos, R., Hunt, J. J., Schaul, T., van Hasselt, H. P., and Silver, D. Successor features for transfer in reinforcement learning. In *Advances in Neural Information Processing Systems*, pp. 4055–4065, 2017.
- Cardwell, N., Cheng, Y., Gunn, C. S., Yeganeh, S. H., and Jacobson, V. BBR: Congestion-based congestion control. *Queue*, 14(5):50, 2016.
- Dhariwal, P., Hesse, C., Klimov, O., Nichol, A., Plappert, M., Radford, A., Schulman, J., Sidor, S., and Wu, Y. OpenAI Baselines. <https://github.com/openai/baselines>, 2017.
- Dong, M., Li, Q., Zarchy, D., Godfrey, P. B., and Schapira, M. PCC: Re-architecting congestion control for consistent high performance. In *NSDI*, volume 1, pp. 2, 2015.
- Dong, M., Meng, T., Zarchy, D., Arslan, E., Gilad, Y., Godfrey, B., and Schapira, M. PCC Vivace: Online-learning congestion control. In *15th USENIX Symposium on Networked Systems Design and Implementation (NSDI 18)*, pp. 343–356. USENIX Association, 2018.
- Duan, Y., Schulman, J., Chen, X., Bartlett, P. L., Sutskever, I., and Abbeel, P. RL²: Fast reinforcement learning via slow reinforcement learning. *arXiv preprint arXiv:1611.02779*, 2016.
- Finn, C., Abbeel, P., and Levine, S. Model-agnostic meta-learning for fast adaptation of deep networks. *arXiv preprint arXiv:1703.03400*, 2017.
- Floyd, S. and Henderson, T. The NewReno modification to TCP's fast recovery algorithm. Technical report, 1999.
- Fontes, R., Afzal, S., Brito, S., Santos, M., and Esteve Rothenberg, C. Mininet-WiFi: Emulating Software-Defined wireless networks. In *2nd International Workshop on Management of SDN and NFV Systems (ManSDN/NFV 2015)*, Barcelona, Spain, November 2015.
- Ha, S., Rhee, I., and Xu, L. CUBIC: A new TCP-friendly high-speed TCP variant. *ACM SIGOPS Operating Systems Review*, 42(5):64–74, 2008.
- Higgins, I., Pal, A., Rusu, A. A., Matthey, L., Burgess, C. P., Pritzel, A., Botvinick, M., Blundell, C., and Lerchner, A. DARLA: Improving zero-shot transfer in reinforcement learning. *arXiv preprint arXiv:1707.08475*, 2017.
- Hwang, K.-S., Wu, C.-S., and Su, H.-K. Reinforcement learning cooperative congestion control for multimedia networks. In *Information Acquisition, 2005 IEEE International Conference on*, pp. 6. IEEE, 2005.
- Kaelbling, L. P., Littman, M. L., and Cassandra, A. R. Planning and acting in partially observable stochastic domains. *Artificial Intelligence*, 101(1-2):99–134, 1998.
- Kong, Y., Zang, H., and Ma, X. Improving TCP congestion control with machine intelligence. In *Proceedings of the 2018 Workshop on Network Meets AI & ML (NetAI'18)*, pp. 60–66, New York, NY, USA, 2018. ACM. ISBN 978-1-4503-5911-5. doi: 10.1145/3229543.3229550. <http://doi.acm.org/10.1145/3229543.3229550>.
- Li, W., Zhou, F., Meleis, W., and Chowdhury, K. Learning-based and data-driven TCP design for memory-constrained IoT. In *Distributed Computing in Sensor Systems (DCOSS), 2016 International Conference on*, pp. 199–205. IEEE, 2016.
- Mandelbaum, A. and Weinshall, D. Distance-based confidence score for neural network classifiers. *arXiv preprint arXiv:1709.09844*, 2017.
- Mania, H., Guy, A., and Recht, B. Simple random search of static linear policies is competitive for reinforcement learning. In *Advances in Neural Information Processing Systems*, pp. 1800–1809, 2018.
- Narasimhan, K., Barzilay, R., and Jaakkola, T. Deep transfer in reinforcement learning by language grounding. *arXiv preprint arXiv:1708.00133*, 2017.
- R.Evans, J.Jumper, J. L. T. C. A. A. A. H. S. K. D. K. D. A. De novo structure prediction with deep-learning based scoring. In *Thirteenth Critical Assessment of Techniques for Protein Structure Prediction (Abstracts)*, pp. 11–12, 2018.
- Ruffy, Fabian, P. M. B. I. Iroko: A framework to prototype reinforcement learning for data center traffic control. In *NeurIPS Symposium*, 2018.
- Schapira, M. and Winstein, K. Congestion-control throw-down. In *Proceedings of the 16th ACM Workshop on Hot Topics in Networks*, pp. 122–128. ACM, 2017.
- Schölkopf, B., Williamson, R. C., Smola, A. J., Shawe-Taylor, J., and Platt, J. C. Support vector method for novelty detection. In *Advances in Neural Information Processing Systems*, pp. 582–588, 2000.
- Schulman, J., Levine, S., Abbeel, P., Jordan, M., and Moritz, P. Trust region policy optimization. In *International Conference on Machine Learning*, pp. 1889–1897, 2015.
- Schulman, J., Wolski, F., Dhariwal, P., Radford, A., and Klimov, O. Proximal policy optimization algorithms. *arXiv preprint arXiv:1707.06347*, 2017.
- Shaio, M.-C., Tan, S.-W., Hwang, K.-S., and Wu, C.-S. A reinforcement learning approach to congestion control of high-speed multimedia networks. *Cybernetics and Systems: An International Journal*, 36(2):181–202, 2005.
- Silva, A. P., Obraczka, K., Burleigh, S., and Hirata, C. M. Smart congestion control for delay-and disruption tolerant networks. In *Sensing, Communication, and Networking (SECON), 2016 13th Annual IEEE International Conference on*, pp. 1–9. IEEE, 2016.
- Silver, D., Huang, A., Maddison, C. J., Guez, A., Sifre, L., Van Den Driessche, G., Schrittwieser, J., Antonoglou, I., Panneershelvam, V., Lanctot, M., et al. Mastering the game of Go with deep neural networks and tree search. *Nature*, 529(7587):484, 2016.
- Silver, D., Schrittwieser, J., Simonyan, K., Antonoglou, I., Huang, A., Guez, A., Hubert, T., Baker, L., Lai, M., Bolton, A., et al. Mastering the game of Go without human knowledge. *Nature*, 550(7676):354, 2017.
- Sutton, R. S., Barto, A. G., et al. *Reinforcement Learning: An Introduction*. MIT Press, 1998.
- Tamar, A., Wu, Y., Thomas, G., Levine, S., and Abbeel, P. Value iteration networks. In *Advances in Neural Information Processing Systems*, pp. 2154–2162, 2016.
- Tarraf, A. A., Habib, I. W., and Saadawi, T. N. Reinforcement learning-based neural network congestion controller for ATM networks. In *Military Communications Conference, 1995 (MILCOM'95), Conference Record*, volume 2, pp. 668–672. IEEE, 1995.
- Vamplew, P., Dazeley, R., Berry, A., Issabekov, R., and Dekker, E. Empirical evaluation methods for multiobjective reinforcement learning algorithms. *Machine Learning*, 84(1-2):51–80, 2011.
- Watkins, C. J. and Dayan, P. Q-learning. *Machine Learning*, 8(3-4):279–292, 1992.
- Winstein, K. and Balakrishnan, H. TCP ex machina: Computer-generated congestion control. *SIGCOMM Comput. Commun. Rev.*, 43(4):123–134, August 2013. ISSN 0146-4833. doi: 10.1145/2534169.2486020. <http://doi.acm.org/10.1145/2534169.2486020>.
- Winstein, K., Sivaraman, A., Balakrishnan, H., et al. Stochastic forecasts achieve high throughput and low delay over cellular networks. In *NSDI*, volume 1, pp. 2–3, 2013.
- Yan, F. Y., Ma, J., Hill, G., Raghavan, D., Wahby, R. S., Levis, P., and Winstein, K. Pantheon: The training ground for internet congestion-control research. Measurement at <http://pantheon.stanford.edu/result/1622>, 2018.
- Zenati, H., Foo, C. S., Lecouat, B., Manek, G., and Chandrasekhar, V. R. Efficient GAN-based anomaly detection. *arXiv preprint arXiv:1802.06222*, 2018.

## 脚注 {#footnotes}

[^1]: <https://github.com/PCCproject/PCC-RL>

[^2]: 在我们的设定中，下一个状态是根据环境的转移动力学抽取的，其中考虑了智能体的动作、其他智能体的动作以及智能体无法获取的参数（例如链路容量）。这使得该问题成为部分可观测马尔可夫决策过程的一个实例（Kaelbling et al., 1998）。

[^3]: 尽管我们的动作形式化定义（周期性速率变化）不如允许发送端选择每个数据包传输的精确时间那样精细，但在当今的传输速率下，后一种形式化方法的实现成本过高。
