---
title: Vest：面向 Rust 的经过验证、安全且高性能的解析与序列化框架
date: 2026-12-02
slug: vest-verified-parsing-serialization
authors:
  - ihsin
categories:
  - 软件工程
---

# Vest：面向 Rust 的经过验证、安全且高性能的解析与序列化框架

原文发表于 USENIX Security 2025（获得 USENIX 制品评估 Available、Functional、Reproduced 徽章）。本文为中文译文，原文及图表的权利归原权利人所有。[论文原文（PDF）](https://tracycy.com/papers/vest-usenix-security25.pdf)

Yi Cai<sup>†*</sup>、Pratap Singh<sup>‡</sup>、Zhengyao Lin<sup>‡</sup>、Jay Bosamiya<sup>¶*</sup><br>
Joshua Gancher<sup>§*</sup>、Milijana Surbatovich<sup>†</sup>、Bryan Parno<sup>‡</sup>

<sup>†</sup>马里兰大学帕克分校；<sup>‡</sup>卡内基梅隆大学；<sup>¶</sup>微软研究院；<sup>§</sup>东北大学<br>
<sup>*</sup>部分工作完成于卡内基梅隆大学

解析器和序列化器需要同时兼顾高性能与对复杂二进制格式的严格遵从，因此往往潜伏着大量软件漏洞。为了从根本上消除这类漏洞，先前已有不少工作尝试为解析与序列化提供可证明的保证。然而，受限于安全性、性能与易用性等方面的问题，未经验证的解析器和序列化器至今仍是业界常态。

为此，本文提出 **Vest**——首个用于构建高性能、经形式化验证的二进制解析器与序列化器的框架。它将出色的表达能力与易用性，同当前最先进的正确性与安全保证结合在一起，并首次提供对基础数字侧信道攻击的防护能力。

大多数开发者只需使用一种富有表达力、类似 RFC 风格的领域特定语言（DSL）来定义二进制格式，Vest 便会自动生成并验证高性能的 Rust 解析器与序列化器实现。这一流程依托我们开发的经验证、可扩展的解析器与序列化器组合子库，领域专家也可以直接使用该库。

我们通过三个真实案例评估了 Vest：比特币区块格式、TLS 1.3 握手消息以及 WebAssembly 二进制格式。结果表明，Vest 生成代码的运行性能与手写的未经验证解析器和序列化器相当（甚至更优），而在验证性能方面，则比同类现有工作快出数个数量级。

<!-- more -->

## 1 引言 {#introduction}

处理不可信二进制数据的代码（例如解析网络数据包或解码文件）往往容易出错，并因此成为可被利用的安全漏洞来源 [26, 27, 44, 46, 61]。这主要源于高性能要求与遵从现有复杂二进制格式之间的目标冲突。

为了同时满足这两点，开发者常常不得不使用 C 这类不安全的底层语言手写解析库。雪上加霜的是，这些库通常还必须支持序列化——如果解析与序列化不能互为逆运算，往往会带来灾难性的安全后果。

针对这一问题，学术界提出了多个经过形式化验证的框架，用于生成具有正确性与安全保证的解析器和序列化器 [25, 50, 54, 57, 59]。但这些工具距离大规模软件工程落地仍有差距：它们要么执行缓慢 [25, 59]，要么验证耗时过长 [50, 54]（导致在设计新格式时极难迭代），要么功能不全 [54]（仅验证解析器而不支持序列化器），要么缺乏抗侧信道保证 [25, 50, 54, 59]，要么暴露出晦涩难用、对开发者极不友好的底层 API [50]。

**我们的方法：**我们提出 Vest，这是首个将表达能力、易用性与最前沿正确性和安全保证融为一体的形式化验证解析与序列化框架，并且首次提供对基础数字侧信道攻击（如时序侧信道）的防护。

开发者只需使用我们简洁且类似 RFC 风格的 DSL（**VestDSL**）描述二进制格式，Vest 即可生成高性能的安全 Rust [35, 43] 解析器与序列化器实现。生成的代码经过精心设计，能够由面向 Rust 的演绎程序验证器 Verus [37, 38] 自动完成验证。开发者随后可以通过直观简洁的接口和便捷的 Cargo 集成，直接在普通 Rust 项目中使用这些生成代码。

VestDSL 的表达能力足以描述现实世界中的复杂格式。其核心创新之一是对*变体格式*（variant format）和*依赖格式*（dependent format）的强力支持。变体格式涵盖可选字段，以及显式带标签、隐式带标签乃至无标签的联合体；依赖格式则同时支持格式内部依赖（例如标签、长度、值格式）和格式外部依赖（这对依赖协议层状态机的格式至关重要）。

对于每一个用 VestDSL 编写的格式，Vest 都会证明对应的解析器和序列化器满足以下性质：**安全性**（杜绝缓冲区溢出、整数溢出、释放后使用等内存错误）、**正确性**（解析器与序列化器互为逆运算，从而消除格式混淆 [59] 与延展性攻击 [50]）以及**抗侧信道性**（具体而言，在源码层面杜绝依赖秘密数据的内存访问或时序差异）。简言之，Vest 让开发者不再需要为安全性、正确性与开发体验之间的权衡而烦恼。

上述保证由 **VestLib** 驱动——这是我们构建的一套经形式化验证、高性能的解析器与序列化器组合子库。解析器组合子（parser combinator）[28] 是一种接收一个或多个参数（其中部分参数本身也可以是解析器组合子）并返回新解析器的函数（序列化器组合子同理）。

尽管 VestDSL 是大多数开发者的主要工作流，VestLib 中的每个组合子在规约、证明和实现层面都遵循一致的接口。这种统一设计使专家能够轻松扩展 VestLib，为复杂格式编写自定义组合子。事实上，近期已有多个项目广泛使用了 VestLib——例如为 X.509 证书格式实现可证明安全的解析器与序列化器 [41]，以及为安全协议自动构建抗侧信道解析器 [52]。

**评估：**我们在三个真实世界案例上评估了 Vest：比特币区块格式、TLS 1.3 握手消息和 WebAssembly 二进制格式，它们均以 VestDSL 编写。[^1]得益于精心的架构设计与 Verus 强大的证明自动化能力，每个案例生成的代码与安全证明都能在数秒内完成验证（相比之下，先前工作往往需要数小时 [50, 54]），从而使在 CI 流水线中纳入解析器与序列化器验证成为现实。

凭借高效的实现，Vest 生成的代码在全部三个案例中的运行性能均可媲美（甚至超越）当前最先进、经手工优化的 Rust 实现。

**局限：**Vest 的安全与正确性保证依赖于验证工具 Verus 本身以及 Rust 编译器（`rustc`）的正确性。特别是，Vest 仅在 Rust 源码层面提供抗侧信道保证；`rustc` 的编译优化可能会破坏这些保证。已有研究 [15, 23] 构建了保持恒定时间性质的编译器，将这些思路引入 Rust 是未来的研究方向。

**主要贡献：**综上所述，本文的贡献包括：

1. 设计了 **VestDSL**，兼顾可读性与真实格式的表达能力，无需开发者具备形式化验证背景即可自动生成经过验证的解析器与序列化器。
2. 提出了一种优雅的、基于 Rust trait 的解析器与序列化器组合子设计，既保证代码可读性，又支持高度自动化的证明。
3. 提出了首个能够自动、通用地生成可抵御基础数字侧信道攻击的解析器与序列化器的方法。
4. 实现了 **Vest**——上述技术的具体落地，也是 Rust 生态中首个经验证的解析与序列化框架。
5. 通过三个真实世界案例对 Vest 进行了详尽评估。

## 2 开发者视角下的 Vest {#a-developers-view-of-vest}

Vest 是一套用于形式化定义二进制格式并据此生成经验证的高效解析器与序列化器的工具链。图 1 展示了 Vest 的整体工作流。首先，程序员使用 VestDSL（一种声明式、类似 RFC 风格的二进制格式定义语言）编写格式的形式化定义（通常参照已有的外部格式规范）。接着，VestDSL 编译器会对该定义进行类型检查，并生成一个包含四个核心部分的 Rust 模块：

1. **数据类型定义（Data Type Definitions）**：与二进制格式结构一一对应的 Rust 数据类型。
2. **受信任规约（Trusted Specifications）**：一组使用 Verus [37, 38] 编写的解析器与序列化器规约，由 VestLib 组合子复合而成，用来刻画该格式的解析与序列化行为。
3. **正确性与安全证明（Correctness and Security Proofs）**：同样以 Verus 编写、可由机器检查的规约正确性与安全证明，由 VestLib 中已有组合子的证明组合构建。
4. **高效实现（Efficient Implementations）**：同样基于 VestLib 组合子复合而成的、经形式化验证的高效安全 Rust 解析器与序列化器实现。

一旦生成的模块通过 Verus 验证，程序员便可通过 Cargo 将其集成到更大的已验证项目 [41, 52] 中，也可以直接集成到未经验证的普通 Rust 项目中——后者甚至无需依赖 Verus。

**受信任组件与非受信任组件：**就安全性而言，Vest 保持了极小的可信计算基（TCB），仅包含 Verus 和 Rust 以及 VestLib 中定义规约组合子与实现组合子形式性质的部分（不足 150 行代码）。如图 1 所示，用户无需为安全性而信任 VestLib 的绝大部分代码、整个 VestDSL 编译器或生成的 Rust 模块，因为这些代码（或其产出）都会经过 Verus 的机械验证。

不过，若要保证生成实现与预期格式的端到端一致性，用户还需要额外信任开发者用 VestDSL 编写的格式定义，以及编译器中将 DSL 定义降级（lower）为 VestLib 规约组合子的那一部分代码。关键在于，生成具体实现的过程依然是*非受信任*的，因为生成的实现代码会被验证必须严格符合生成的规约。

下面我们从高层次介绍 Vest 的核心特性，并说明 VestDSL 与 VestLib 是如何协同工作的。

<figure markdown>
  ![Vest 工作流图：从外部格式规范编写 .vest 文件，经 VestDSL 编译并结合 VestLib 生成包含数据类型、规约、安全证明与实现的 .rs 文件，由 Verus 机械验证后通过 Cargo 集成到已验证或未验证的 Rust 项目中。](../assets/vest-verified-parsing-serialization/fig1-workflow.png){ loading=lazy }
  <figcaption><strong>图 1：Vest 工作流。</strong>就安全性而言，我们仅需信任 VestLib 的形式化规约和 Verus，其余部分均无需信任，因为它们（或其输出）都会由 Verus 进行机械验证。就与预期格式的兼容性而言，我们还需要信任开发者用 VestDSL 编写的格式定义，以及编译器中将 DSL 定义降级为 VestLib 规约组合子的部分。</figcaption>
</figure>

### 2.1 VestDSL：二进制格式的形式化定义 {#vestdsl-formal-definitions-of-binary-formats}

我们先来看看现有非形式化方式定义二进制格式所面临的难题，再说明 VestDSL 如何通过形式化、无歧义的描述来解决这一问题。

**非形式化地定义二进制格式：**现有的二进制格式通常定义在 RFC 或其他技术文档中，常常将英文自然语言描述与类 C 类型定义混杂在一起。这种非形式化方式很容易引入隐含约束和歧义。例如，TLS 1.3 规范这样定义 `HelloRetryRequest` 消息：

> “出于与中间盒向后兼容的考虑，`HelloRetryRequest` 消息采用与 `ServerHello` 相同的结构，只是将 `Random` 字段设为 `HelloRetryRequest` 的 SHA-256 特殊值：`CF 21 AD 74 E5 9A 61 11 BE 1D 8C 02 1E 65 B8 91 C2 A2 11 16 7A BB 8C 5E 07 9E 09 E2 C8 A8 33 9C`。” [51]

RFC 并没有为 `HelloRetryRequest` 给出独立明确的结构定义，而是*提醒*实现者：在收到类型为 `server_hello` 的握手消息时，解析器应先检查 `Random` 字段是否等于上述特殊字节序列。如果相等，则必须将后续字节按 `HelloRetryRequest` 消息处理——它与 `ServerHello` *结构*相同，但在握手协议上下文中的*行为*却截然不同。

再看另一个例子——TLS 的 ClientHello 填充扩展（padding extension），其格式与约束几乎是“举例子式”地描述的：

> “该扩展的 `extension_data` 由任意数量的零字节组成。例如，最小的 `padding` 扩展长度为 4 字节，编码为 `0x00 0x15 0x00 0x00`。客户端必须（MUST）用零字节完全填满该填充扩展，不过 `padding` 的 `extension_data` 字段可以为空。” [36]

即便是现有的经验证二进制格式框架，也缺乏足够的表达能力来恰当描述条件格式或依赖格式中的这类特设约束 [50, 54, 59]。它们往往只能退而求其次，采用*分阶段解析*（staged parsing），或要求程序员手工实现并验证这些特设约束。

**形式化地定义二进制格式：**VestDSL 是一种富有表达力、声明式、无歧义的格式描述语言，内置了一套用于*形式化*定义二进制格式的语言构造。程序员可以用 VestDSL 表达基础格式（如定长和变长整数、字节数组）、带约束的格式（如常量、限定范围的整数）、结构化格式（如顺序组合与分支选择），乃至格式内部和格式之间的依赖关系（例如带标签联合体这类参数化格式）。

每一种高层 DSL 构造在 VestLib 中都有一个与之等价的组合子，赋予其精确的*形式语义*。举个简单的例子，VestDSL 中的结构体格式 `a = { x: u8, y: u8 }` 定义了一个由两个连续字段 `x` 和 `y` 组成的结构，两者均为无填充的 8 位无符号整数。其形式语义对应的解析器会从输入缓冲区依次读取两个字节，并映射到结构体的 `x` 和 `y` 字段；对应的序列化器则读取结构体的 `x` 和 `y` 字段，按顺序写入输出缓冲区。

与非形式化的自然语言不同，VestDSL 能让程序员以精确、无歧义的方式刻画二进制格式的种种细节。例如，图 2 展示了如何用 VestDSL 形式化定义 `ServerHello` 与 `HelloRetryRequest` 的分支选择，以及 ClientHello 填充扩展的依赖和约束。

首先，我们定义一个名为 `sh_or_hrr` 的格式，它包含一个依赖字段 `@random`，以及一个根据 `@random` 的值在两个子格式间做选择的 `payload` 字段。`choose` 构造的作用类似于 Rust 等语言中的 `match` 语句：它接收一个依赖字段（以 `@` 符号标记），并通过模式匹配其取值来选择不同格式。在这个例子中，如果 `@random` 的值等于 RFC 规定的特殊字节序列，该消息就是 `hello_retry_request`；否则（以通配符 `_` 表示）就是 `server_hello`，两者各自遵循精确定义的格式。

类似地，我们也可以形式化定义 `padding_extension` 格式：它以一个 `u16` 参数指定 `extension_data` 的长度，并约束其内容必须是一个由零字节组成的向量（记为 `>>= Vec<zero_byte>`）。

```text
sh_or_hrr = {
    // 省略部分字段
    @random: [u8; 32],
    payload: choose (@random) {
        [0xcf, 0x21, 0xad, 0x74, 0xe5, 0x9a, 0x61, 0x11,
         0xbe, 0x1d, 0x8c, 0x02, 0x1e, 0x65, 0xb8, 0x91,
         0xc2, 0xa2, 0x11, 0x16, 0x7a, 0xbb, 0x8c, 0x5e,
         0x07, 0x9e, 0x09, 0xe2, 0xc8, 0xa8, 0x33, 0x9c] => hello_retry_request,
        _ => server_hello,
    },
}

padding_extension(@len: u16) = {
    extension_data: [u8; @len] >>= Vec<zero_byte>,
}
```

*图 2：VestDSL 示例。*

### 2.2 VestLib：经验证的解析器与序列化器 {#vestlib-verified-parsers-and-serializers}

当程序员用 VestDSL 写好二进制格式的形式化定义后，VestDSL 编译器会自动生成对应的 Rust 数据类型定义、高效的解析器与序列化器实现，以及用于证明的 Verus [37, 38] 注解。Verus 是一款先进的面向 Rust 的半自动化程序验证器。

**Verus 背景简介：**虽然 Vest 生成的代码可以通过 Cargo 直接集成到未经验证的 Rust 项目中，但了解 Verus 的若干核心特性依然很有帮助，因为生成代码中包含用 Verus 编写的规约与证明部分（见图 1）。具体来说，Verus 允许为每个 Rust 函数添加前置条件（`requires`）和后置条件（`ensures`）注解，这些注解会被自动翻译成逻辑公式，交由底层 SMT 求解器验证。

此外，Verus 还支持*幽灵代码*（ghost code，例如标记为 `spec` 或 `proof` 的函数），它们不会在运行时执行，仅用于辅助推导程序行为。在 Vest 中，我们利用这些幽灵函数精确定义解析器与序列化器的形式语义，并刻画其正确性与安全性质。最终，借助 Verus，我们在 VestLib 中构建了一套模块化、可复用的规约、证明与实现，供 VestDSL 编译器在编译用户定义格式时广泛调用。

**理解生成的代码：**VestDSL 编译器将每个 DSL 构造直接翻译为 VestLib 中的底层组合子，后者充当底层格式的中间表示。例如，前文提到的结构体格式 `a = { x: u8, y: u8 }` 在底层会被翻译为一个 `Pair` 组合子（顺序组合两个 `U8` 组合子），外层再套一个 `Mapped` 组合子，用来在 `Pair` 的结果与结构体字段 `x`、`y` 之间相互映射（解析时正向映射，序列化时逆向映射）。

对于每一个组合子，VestLib 都同时提供三部分内容：一份定义解析与序列化形式语义的 Verus 规约、一份针对该规约的正确性与安全证明，以及一份经证明严格遵守该规约的高性能实现。

至关重要的一点在于，VestLib 的组合子经过精心设计，拥有高度统一的接口，使得它们可以毫不费力地组合成复杂格式。换句话说，对于用户定义的复杂格式（通常远比仅含两个整数字段的结构体复杂），VestDSL 编译器可以直接拼接库中已有的组合子定义，自底向上构建出完整的规约、证明以及对应的可执行实现。

图 3 给出了一个分步示例，展示了编译 TLS 1.3 `server_hello` 格式的 VestDSL 描述所产生的各个产物。

（a）中的 `server_hello` 格式规定了一组按顺序排列的字段，其中既包含基础格式（如 `u8`），也包含在规约别处定义的子格式。VestDSL 编译器首先生成对应的 Rust 数据类型定义 `ServerHello`（b），其结构与二进制格式一一对应，作为序列化字节在内存中的结构化表示。

随后，编译器基于 VestLib 组合子生成两个包含该格式中间表示的函数。借助 VestLib 组合子兼具规约与已验证实现的双重形态，编译器生成了结构高度一致的两个版本：规约版本 `spec_server_hello`（c）和可执行版本 `server_hello`（d）。用于构建 `spec_server_hello` 的规约组合子采用纯函数式风格，力求简洁易推理，但直接执行效率过低；而 `server_hello` 由可执行组合子（`exec` combinator）构成，不仅经过验证，而且在调用时会展开为高效代码（e），从而实现高效的零拷贝解析与原地序列化。

**（a）TLS 1.3 `ServerHello` 的 VestDSL 规约：**

```text
server_hello = {
    legacy_session_id_echo: session_id,
    ciphersuite: cipher_suite,
    const legacy_compression: u8 = 0,
    extensions: server_extensions,
}
```

**（b）对应的 Rust 数据类型定义：**

```rust
struct ServerHello<'a> {
    legacy_session_id_echo: SessionId<'a>,
    ciphersuite: CipherSuite,
    legacy_compression: u8,
    extensions: ServerExtensions<'a>,
}
```

**（c）格式的形式语义（规约组合子）：**

```rust
spec fn spec_server_hello() -> SpecServerHelloCombinator {
    Mapped(Pair(spec_session_id(),
           Pair(spec_cipher_suite(),
           Pair(Refined(U8, |x: u8| x == 0),
                spec_server_extensions()))),
           ServerHelloIso)
}
```

**（d）基于组合子的可执行实现：**

```rust
exec fn server_hello() -> (o: ServerHelloCombinator)
    ensures o.view() == spec_server_hello() {
    Mapped(Pair(session_id(),
           Pair(cipher_suite(),
           Pair(Refined(U8, |x: u8| x == 0),
                server_extensions()))),
           ServerHelloIso)
}
```

**（e）调用 `server_hello().parse(&buf)` 时可执行组合子展开后的等价逻辑：**

```rust
let (n, session_id) = session_id().parse(&buf)?;
let (n, cipher_suite) = cipher_suite().parse(&buf[n..])?;
let (n, legacy_compression) = U8.parse(&buf[n..]).refined(|x| x == 0)?;
let (n, server_extensions) = server_extensions().parse(&buf[n..])?;
ServerHello { legacy_session_id_echo, cipher_suite,
              legacy_compression, server_extensions }
```

*图 3：TLS 1.3 中 `ServerHello` 消息的 VestDSL 规约（a）、对应的 Rust 数据类型定义（b）、格式的形式语义（c）、基于组合子的格式实现（d），以及调用 `server_hello().parse(&buf)` 展开可执行组合子后的效果（e）。为简洁起见略去部分细节。*

### 2.3 集成到大型项目 {#integration-with-larger-projects}

解析器和序列化器往往只是大型系统中的一个环节，因此 Vest 在设计上十分注重与现有 Rust 项目的顺畅集成。

为了避免过多的数据拷贝，先前的经验证二进制解析器生成器要么要求程序员编写复杂的语义动作（semantic action）[54]，要么要求调用一系列底层的校验器（validator）、访问器（accessor）、跳转器（jumper）和读取器（reader）来完成解析，再用底层的写入器（writer）和终结器（finalizer）来完成序列化 [50]。

相比之下，Vest 对字节数组原生支持*零拷贝*解析：解析得到的数据类型（例如图 3（b）中的 `struct ServerHello<'a>`）直接持有指向输入缓冲区的引用，而不是把字节拷贝进结构体中。[^2]Vest 借助 Rust 的*生命周期*（lifetime）机制实现了这一点，通过生命周期封装解析结果与输入缓冲区之间的别名关系。如果没有生命周期，我们就不得不为每个解析器编写复杂且特设的分离逻辑谓词来证明内存安全。

最终，Vest 在不牺牲性能的前提下提供了简洁、符合 Rust 习惯的开发者接口。开发者只需在自己（已验证或未验证）的 Rust 项目中将 VestLib 添加为依赖、导入生成的模块，就能以“一行代码”的方式在业务代码中使用生成的 `server_hello` 解析器与序列化器：

```rust
let (consumed, msg1) = server_hello().parse(&ibuf)?;
// 构造新消息 msg2 准备写回
let len = server_hello().serialize(&mut obuf, &msg2, 0)?;
```

其中，`parse` 函数直接作用于字节切片（Rust 中的 `&[u8]`）；`serialize` 函数则接收一个可变缓冲区引用（`&mut Vec<u8>`）与偏移量（上例中为 `0`），将序列化后的字节*原地*写入缓冲区，全程无需堆内存分配。因此，生成的解析器与序列化器不仅经过了正确性与安全性验证，而且用起来顺手、跑起来高效。借助 Vest，程序员可以专注于系统的高层设计，将解析与序列化的底层繁琐细节放心交给 VestDSL 编译器和 VestLib。

## 3 Vest 的设计 {#vests-design}

本节介绍 Vest——这一面向经验证二进制解析与序列化的新型框架的设计。Vest 由两部分组成：简洁而富有表达力的前端二进制格式定义语言 **VestDSL**（[§3.1](#a-language-for-defining-binary-formats)），以及后端的解析器与序列化器组合子库 **VestLib**（[§3.2](#a-compositional-combinator-library)），后者为 VestDSL 定义的格式提供最前沿的正确性、安全性与性能保障。

### 3.1 用于定义二进制格式的语言 {#a-language-for-defining-binary-formats}

先前的经验证二进制解析与序列化框架要么缺少高层格式定义语言 [57]，要么将格式定义作为元程序嵌入到证明助手中 [25, 59]，要么表达能力受限 [50]。我们认为，一种既具表达力又对用户友好的格式定义语言，是弥合非形式化二进制规范与经验证解析器和序列化器之间鸿沟的关键。

因此，我们将 VestDSL 设计为一门独立的二进制格式定义语言，其语义通过 VestLib 给出。每一条 VestDSL 格式定义都对应一个 Rust 数据类型和一个 VestLib 组合子，后者规定了解析与序列化的行为及其应满足的安全性质。图 4 列出了 VestDSL 的主要语法构造、直观含义以及在 VestLib 中的对应语义。

| 编号 | VestDSL 语法 | 说明 | VestLib 语义 |
| :---: | :--- | :--- | :--- |
| ① | `[u8; N]` | 定长字节数组 | `bytes::Fixed::<N>` |
| ② | `u8, u16, u24, u32, u64` | 定长无符号整数 | `U8, U16Le, U16Be, U24Be, U24Le, ...` |
| ③ | <code>u16 &#124; 8..0xFFFE</code> | 带约束的整数 | <code>Refined(U16Le, &#124;x: u16&#124; 8 &lt;= x &lt;= 0xFFFE)</code> |
| ④ | `const a: [u8; 48] = [0; 48]` | 常量字节数组 | <code>Refined(bytes::Fixed::&lt;48&gt;, &#124;x: &amp;[u8]&#124; x == &amp;[0; 48])</code> |
| ⑤ | `b(@len: u24) = [u8; @len]` | 变长字节数组 | `fn b(len: u24) -> _ { bytes::Variable(len.into()) }` |
| ⑥ | `c = { @x: u24, y: b(@x) }` | 含依赖字段的结构体 | <code>Mapped(Pair(U24Le, &#124;x: u24&#124; b(x)), CIso)</code> |
| ⑦ | `d(@cnt: u64) = [a; @cnt]` | 按计数定界的重复 | `fn d(cnt: u64) -> _ { RepeatN(a(), cnt.into()) }` |
| ⑧ | `e = { @len: u8, v: [u8; @len] >>= Vec<d> }` | 按长度定界的重复 | <code>Mapped(Pair(U8, &#124;len&#124; AndThen(bytes::Variable(len.into()), Repeat(d()))), EIso)</code> |
| ⑨ | `g = Option<[u8; 32]>` | 可选值 | `Opt(bytes::Fixed::<32>)` |
| ⑩ | `f = enum { A = 1, B = 2 }` | 有限枚举 | <code>Refined(U8, &#124;x&#124; x == 1 &#124;&#124; x == 2)</code> |
| ⑪ | `h(@flag: f) = choose(@flag) { A => c, B => e }`<br>`i = { @tag: f, y: h(@tag) }` | 隐式带标签与显式带标签联合体 | `fn h(flag: F) -> _ { Mapped(Choice(Cond(flag == F::A, c()), Cond(flag == F::B, e())), HIso) }`<br><code>Mapped(Pair(f(), &#124;tag&#124; h(tag)), IIso)</code> |
| ⑫ | <code>msg = choose { A(u8 &#124; ..0xfe), B(u8 &#124; 0xff) }</code> | 无标签联合体 | <code>Mapped(Choice(Refined(U8, &#124;x&#124; 0 &lt;= x &lt;= 0xFE), Refined(U8, &#124;x&#124; x == 0xFF)), MsgIso)</code> |

*图 4：VestDSL 语法及其在 VestLib 中的语义。`u8`、`u16` 等为基础格式；`a`、`b` 等为用户定义的格式名称；`choose`、`const` 等为 VestDSL 关键字；`Fixed`、`Refined`、`Mapped` 等为 VestLib 规约组合子。`CIso`、`EIso` 等是在匿名结构类型与对应的（同构）名义 Rust 数据类型之间进行转换的函数。*

**字节、整数与精化约束：**图 4 的前四行展示了 VestDSL 对各类字节数组和整数的一等支持，它们是构建二进制格式的基本积木。语法 `[u8; N]` 表示长度为 `N` 的定长字节数组，其语义映射到 VestLib 中的 `bytes::Fixed::<N>` 组合子，用于解析和序列化固定长度的字节。

VestDSL 中的 `u8`、`u16`、`u32` 和 `u64` 表示定长无符号整数，分别映射到 Rust 中对应的基础类型。VestDSL 允许指定整数的字节序（默认为小端序），并自动选用对应的 VestLib 组合子；例如，`U16Le` 定义了一个从输入缓冲区读取 2 字节并按小端序解释为 16 位无符号整数的解析器（序列化则反向操作）。VestDSL 还支持 `u24`（例如 TLS 中就会用到，见 [§6.2](#tls-13-handshake-messages)）；为了在 VestLib 中支持 `u24`，我们在内部采用 3 字节数组，并提供该数组与（范围受限的）`u32` 之间经过验证的双向转换。

除了基础整数和字节数组，VestDSL 还支持对格式取值施加特定约束。图 4 第 ③ 行和第 ④ 行分别展示了限定取值范围的 16 位整数和取常数值的 48 字节数组。VestDSL 将这类*精化*（refinement）格式映射到 VestLib 的 `Refined` 组合子，它在解析之后和序列化之前都会检查给定谓词。精化格式在 Rust 中与底层基础格式使用相同的类型，但所有值都必须满足谓词约束。

**参数化格式与依赖格式：**VestDSL 对参数化格式和依赖格式提供了强力支持，这对于字段结构或长度取决于其他字段或外部参数的二进制格式不可或缺。语法 `format(@x: a) = ... @x ...` 定义了一个带有*外部*依赖的格式，其中格式 `a` 的值 `@x` 作为参数传入并在格式定义中使用。

参数化格式的语义对应于函数。例如，第 ⑤ 行的 `b(@len: u24) = [u8; @len]` 定义了一个包含变长字节数组的参数化格式，其语义是一个接收 `u24` 长度并返回 `bytes::Variable` 组合子的函数，用于解析或序列化动态长度的字节。

VestDSL 同样支持格式*内部*的依赖，如第 ⑥ 行的 `c = { @x: u24, y: b(@x) }`。此处格式 `c` 是一个包含两个字段的结构体：`@x` 为 24 位无符号整数，`y` 为长度取决于 `@x` 的字节数组。对于所有结构体格式，VestDSL 会先将其映射为 VestLib 中的（依赖）`Pair` 组合子：先解析（或序列化）第一个字段，再根据其取值决定第二个字段的解析与序列化行为。

然而，作为通用组合子，`Pair` 操作的是匿名元组；如果 VestDSL 只用 `Pair` 来编码依赖结构体，用户就不得不面对 `(u24, byte_array)` 这样不够直观的元组类型。因此，VestDSL 进一步借助 VestLib 的 `Mapped` 组合子，在匿名元组与对应的名义 Rust 结构体（如带有 `x` 和 `y` 字段的结构体 `C`）之间建立转换。

**有界重复：**二进制格式中另一种常见模式是连续排列的*同构*数据元素序列，通常称为列表或向量格式。为了安全性和可预测的解析行为，这类重复格式往往需要限定边界——要么由前置的计数（count）字段指明元素个数，要么由前置的长度（length）字段指明后续元素总共占用的字节数。

VestDSL 同时支持这两种重复形式，如图 4 第 ⑦ 行和第 ⑧ 行所示。语法 `[a; N]` 表示格式 `a` 重复固定次数 `N`，其中 `N` 可以是整型常量，也可以是依赖值。该构造的语义由 VestLib 的 `RepeatN` 组合子给出，它接收一个组合子与整数 `n`，将该组合子恰好重复执行 `n` 次。

另一方面，第 ⑧ 行中的 `[u8; @len] >>= Vec<d>` 定义了按长度定界的重复。中缀运算符 `>>=`（单子绑定，monadic bind）用于将已解析出的字节*重新解释*为另一种格式，而 `Vec` 构造用于定义格式 `d` 的*无界*重复（对应 `Repeat` 组合子）。关键之处在于，由 `AndThen` 组合子定义的 `>>=` 语义出于安全要求，强制保证 `Vec<d>` 必须恰好消费完 `@len` 个字节。上述两种重复格式在 Rust 中都对应 `Vec<T>`，其中 `T` 为被重复格式的数据类型。

**变体格式：**在经验证的解析器与序列化器框架中，*变体格式*（variant format）是最有趣也最具挑战性的一类格式，常用来描述具有多种可能形态的结构。最简单的变体格式是*可选*格式，如图 4 第 ⑨ 行所示。格式 `g` 用 `Option` 包装了一个 32 字节数组，其语义由 `Opt` 组合子定义：解析时调用内部组合子，若失败则返回 `None`；序列化时若值为 `Some` 则序列化内部值，若为 `None` 则什么都不做。

更复杂的变体格式包括联合体（union），可分为*隐式带标签*、*显式带标签*以及*无标签*三种。例如，第 ⑪ 行中的格式 `h` 是一个隐式带标签联合体，它在格式体内通过 `choose` 构造，根据外部枚举参数 `@flag` 的值动态选择格式 `c` 或 `e`。若在结构体中把 `@tag` 字段直接放在联合体字段之前，就构成了显式带标签联合体，如格式 `i` 所示。

VestDSL 通过组合 VestLib 的 `Choice`、`Cond` 和 `Mapped` 组合子来定义带标签联合体的语义。（有序）`Choice` 组合子接收两个组合子，若第一个成功则返回其结果，否则回溯并尝试第二个；`Cond` 组合子接收一个布尔表达式，仅当表达式为真时才调用内部组合子；最后，`Mapped` 组合子在解析后和序列化前应用结构化和类型（嵌套 `Either`）与 Rust 名义 `enum` 类型之间的同构映射，从而像结构体一样为用户提供符合直觉的接口。对于第 ⑫ 行 `msg` 这样的无标签联合体，VestDSL 同样使用 `Choice` 和 `Mapped` 定义其语义。

需要注意的是，变体格式只是*有条件安全*的。例如，如果我们把第 ⑨ 行改成 `Option<[u8; 0]>`，或者把第 ⑫ 行改成 `choose { A(u8 | 0..7), B(u8 | 5..10) }`，两者都不再安全。我们将在 [§4](#vests-correctness-and-security) 讨论此类格式的形式化安全性，并在 [§6](#case-studies) 给出更多实例。

### 3.2 可组合的组合子库 {#a-compositional-combinator-library}

接下来我们介绍 VestLib——一套基于 Verus 构建的经验证解析器与序列化器组合子库。除了作为 VestDSL 的语义基石，专家开发者也可以直接使用 VestLib 实现自定义的新组合子。VestLib 中的所有组合子都以*高性能*为目标，既包括生成代码的运行性能，也包括形式化验证的速度。

我们充分利用了 Rust 与 Verus 强大的 trait 机制来实现组合子库。在 Rust 中，trait 定义了一组类型必须实现的方法和关联类型，类似于其他语言中的接口或类型类（type class）。例如，可以定义一个包含关联类型 `Output` 和 `parse` 方法的 `Parser` trait，该方法接收字节切片并返回 `Self::Output` 类型的值：

```rust
trait Parser {
    type Output;
    fn parse(&self, input: &[u8]) -> Self::Output;
}
```

通过将组合子定义为实现特定 trait 的一阶普通类型（即 Rust 中的 `struct`），VestLib 规避了形式化验证包含任意高阶函数的数据结构所带来的巨大复杂性。相反，为某个 Vest 组合子证明的定理可以被任何组合它的上层组合子*自动*继承，从而大幅降低证明负担并显著缩短验证时间。

<figure markdown>
  ![VestLib 基于 trait 的架构图：SpecCombinator 定义 spec fn parse 和 serialize；SecureCombinator 扩展 SpecCombinator 并通过 Verus 证明定理、引理和推论；Combinator 实现 View trait，其视图为 SecureCombinator，可执行实现通过 Verus 验证严格遵守 SpecCombinator。](../assets/vest-verified-parsing-serialization/fig5-vestlib-traits.png){ loading=lazy }
  <figcaption><strong>图 5：VestLib 基于 trait 的架构。</strong></figcaption>
</figure>

如 [§2](#a-developers-view-of-vest) 所述，VestLib 的设计力图将组合子的规约、实现与正确性证明清晰分离。我们通过三个核心 trait 来实现这一接口：`Combinator`、`SpecCombinator` 和 `SecureCombinator`，三者的交互关系如图 5 所示。

任何实现了 `SpecCombinator` trait 的类型都是一个 `SpecCombinator`，它定义了组合子的*规约*（即数学视图），包含 Verus `spec` 模式下的幽灵函数 `parse` 和 `serialize`，以及表示该格式抽象数据类型的关联类型 `Type`。与之相对，`Combinator` 定义了该格式的具体数据类型，以及用于解析和序列化的高效 `exec` 模式可执行实现，并经证明与对应的 `SpecCombinator` 行为一致。`SecureCombinator` 则是 `SpecCombinator` 的子 trait，规定了一组必须得到证明的正确性与安全性质，只有完成这些证明的 `SpecCombinator` 才被视为安全的。

值得注意的是，每个 `Combinator` 都必须实现 `View` trait，并且我们通过 Rust 层面的 trait 约束强制要求该视图必须是一个 `SecureCombinator`。这一设计带来两大益处：首先，它迫使 VestLib 开发者必须为每个可执行组合子给出行为规约，否则 Rust 编译器会直接报错提示未实现 `View` trait；其次，它通过要求为 `SecureCombinator` 中的性质提供机器检查的证明，确保开发者编写的规约本身是正确且安全的。

正是由于摒弃了高阶函数，这种基于 trait 的设计带来了极快的验证速度，让开发者能够流畅地在“编写规约、实现代码、完成验证”的工作流中快速迭代。关于组合子设计的更多细节见[附录 A](#detailed-trait-definitions)。

## 4 Vest 的正确性与安全性 {#vests-correctness-and-security}

强有力的正确性与安全保证是 Vest 的核心所在，主要体现在三个维度：

- **功能正确性与内存安全**[^3]：Vest 的所有可执行解析器和序列化器都被证明与其规约等价（[§3.2](#a-compositional-combinator-library)），而这些规约都是作用在数学字节序列上的简洁纯函数。功能等价性天然排除了崩溃、不终止、内存不安全以及整数溢出等问题。
- **解析器与格式安全性：**[§3.2](#a-compositional-combinator-library) 中的 `proof fn` 为每个组合子证明了强安全引理（[§4.1](#formal-correctness-of-binary-formats)）。本质上，每个解析器和序列化器必须互为逆运算，这从根本上消除了格式混淆 [59]、延展性攻击 [50] 等一大类漏洞。
- **抗侧信道能力：**Vest 的一项关键创新是支持侧信道安全，防止处理秘密数据的解析器通过执行时间或内存访问模式泄露信息。我们采用类型抽象机制，以通用方式保护解析器组合子免受侧信道攻击（[§4.2](#side-channel-security)）。

### 4.1 二进制格式的形式化正确性 {#formal-correctness-of-binary-formats}

下面概述所有 VestLib 组合子共同满足的核心正确性与安全保证。正如先前工作（例如 Comparse [59]）所指出的，我们需要解析器与序列化器互为逆运算。强制要求二者互逆可以排除一大类安全漏洞，下文将具体说明。

为了形式化定义互逆性质，我们先给出二进制格式及其组成操作的形式化定义。记 <i>B</i> = {0, …, 255}<sup>*</sup> 为所有字节序列构成的集合。一个二进制格式 <i>F</i> 是一个三元组 (<i>T</i>, <i>P</i>, <i>S</i>)，其中：<i>T</i> 是一个抽象数据类型；<i>P</i> : <i>B</i> → (<i>T</i> × ℕ) + ⊥ 是一个偏解析函数，将字节序列映射为 <i>T</i> 中的表示以及已解析的字节数；<i>S</i> : <i>T</i> → <i>B</i> 是一个全序列化函数，返回一个字节序列。当输入不符合预期或格式错误（例如剩余字节不足）时，解析器可能失败并返回 ⊥。

我们通过两条**往返定理**（Round Trip Theorem）来形式化表述互逆性质，并为 Vest 中的所有格式（包括 [§6](#case-studies) 的全部案例）证明了这两条定理。

> **定理 1（第一往返定理）：**对任意二进制格式 <i>F</i> = (<i>T</i>, <i>P</i>, <i>S</i>)，若 <i>S</i>(<i>v</i>) 返回 <i>b</i> ∈ <i>B</i>，则 <i>P</i>(<i>b</i>) ≠ ⊥ 且返回 (<i>v</i>, |<i>b</i>|)，其中 |<i>b</i>| 为 <i>b</i> 的长度。

直观来看，定理 1 说明：如果将一个结构化值序列化得到一段字节序列，那么解析这段字节序列必然成功并还原出原始值。这刻画了解析器相对于序列化器的正确性。

> **定理 2（第二往返定理）：**对任意二进制格式 <i>F</i> = (<i>T</i>, <i>P</i>, <i>S</i>)，若 <i>P</i>(<i>b</i>) ≠ ⊥ 且返回 (<i>v</i>, <i>n</i>)，则 <i>S</i>(<i>v</i>) ≠ ⊥ 且返回 <i>b</i>[0, …, <i>n</i>]。

类似地，定理 2 说明：如果解析成功，那么将解析结果重新序列化必然得到完全相同的字节缓冲区（不含解析后剩余的尾部字节）。这刻画了序列化器相对于解析器的正确性。

至关重要的一点是，这两条定理足够强，能够直接推导出二进制解析器与序列化器的多项重要安全性质。例如，由第一往返定理可以证明序列化器是*单射*（injective）的——即不同的结构化值总是会被序列化成不同的字节序列。这保证了每段字节序列唯一对应一个结构化值，从而防止可能导致格式混淆攻击的格式歧义 [59]。

同理，由第二往返定理可以证明解析器具有*不可延展性*（non-malleable）——即无法通过篡改字节序列来欺骗解析器得到相同结果。这确保了每个良构的结构化值都只有唯一的字节序列编码，从而杜绝一大类解析器延展性攻击 [50, 54]。

**辅助引理：**为了证明上述往返性质，我们为每个组合子引入了若干辅助引理。首先，沿袭先前工作 [50, 59]，我们证明特定解析器满足*前缀引理*（prefix lemma）：如果字节序列 <i>b</i> 能解析为值 <i>v</i>，那么任意扩展序列 <i>b</i> + <i>b′</i> 也必然解析为 <i>v</i>，且消费的字节数完全相同。前缀引理对于顺序组合格式（如结构体和重复结构）的解析至关重要，因为解析器必须明确知道前一个字段在何处结束、下一个字段从何处开始。

其次，我们证明特定解析器之间*互不相交*（disjoint），以保证无标签联合体的无歧义性（[§3.1](#a-language-for-defining-binary-formats)、[§6.3](#webassembly-binary-format)）。这里我们再次借助 Rust 的 trait 系统实现可组合验证：只需为高阶组合子（如 `Pair`、`Choice`）泛化地实现不相交引理，即可自动推导出用户自定义组合子的互不相交性。

最后，我们证明每个组合子的*产出性*（productivity），确保一次成功的解析或序列化至少会消费或产生一个字节。类似于正则表达式导数理论 [48]，每当我们需要将一个组合子应用零次或多次（如 `Opt`、`Repeat`）时，都要求该组合子满足产出性。

### 4.2 侧信道安全 {#side-channel-security}

**动机：**对于处理机密数据的解析器和序列化器而言，抵御侧信道攻击尤为重要。以虚拟专用网（VPN）协议为例，通信双方通过公网交换加密的 IP 数据包。当加密数据包到达时，接收方需按照 IP 数据包格式解析解密后的内容；如果解析器的执行时间依赖于被解析的数据值，就可能泄露机密的 IP 流量信息。针对 Zcash 区块链 [56] 和 mbedTLS 库 [6] 的此类攻击已被实际演示，充分凸显了抗侧信道解析与序列化的重要性。

**我们的方法：**借鉴先前工作 [62]，Vest 通过支持一种*类型抽象*（type abstraction）机制来抵御经典的数字侧信道攻击。该技术将机密数据封装在一个不透明的包装类型（opaque wrapper type）中，使应用代码无法利用该类型的值来影响控制流或内存访问。我们的包装类型阻止外部代码访问单个字节的具体取值，但并不阻止代码获取受保护字节串的长度，或将其切分成多个子片段。因此，我们的抗侧信道性质保护的是数据内容的机密性，而不隐藏其长度。

要构造这样的不透明包装类型，一种朴素的做法是在 Vest 内部硬编码某个特定包装器（例如名为 `SecretBytes` 的类型）。虽然这对简单场景够用，但高级应用往往需要自定义安全策略（例如降密策略，declassification [24]），这就要求用户能够编写实现特定策略的自定义不透明包装类型。若在 Vest 中硬编码 `SecretBytes`，就会阻止应用自行定义包装类型（除非分叉修改 Vest），相当于强迫所有用户接受我们预设的单一安全策略。

与之不同，我们的侧信道安全方案并不固定某个“秘密”类型，而是针对缓冲区暴露一组接口，明确规定解析和序列化分别需要哪些操作。由此，Vest 能够精确地为所有支持恒定时间解析的格式（即解析过程不依赖读取具体字节值的格式）提供恒定时间解析保证。用户只需根据自身安全策略定义不透明类型并实现我们的接口，即可无缝接入 Vest。

我们通过 Rust trait 定义这套缓冲区接口。最严格的接口是 `VestInput` 和 `VestOutput` 这两个 trait，它们仅允许读取缓冲区长度以及获取或设置缓冲区的子范围。而对于那些必须查看具体数据内容的解析器与序列化器（例如在 2 个字节与 `u16` 之间转换），我们提供了扩展自严格接口的 `VestPublicInput` 和 `VestPublicOutput`。这两个接口面向完全公开的字节数据，允许代码在底层缓冲区与 Rust 的 `u8` 切片之间自由转换。完整的缓冲区接口 trait 定义见[附录 A](#detailed-trait-definitions)。

**使用场景：**VestDSL 默认生成操作 `VestPublicInput` 和 `VestPublicOutput` 类型的解析器与序列化器，从而支持包含基础整数类型和任意数据依赖的丰富二进制格式（这类格式在解析时往往必须检查输入字节的值）。而对于需要抗侧信道的格式，开发者可以直接使用 VestLib 并定义前文所述的自定义 `SecretBytes` 类型：`SecretBytes` 既可以仅实现 `VestInput` 和 `VestOutput`，永久隐藏底层字节；也可以在受用户自定义降密约束的前提下，允许读取特定索引处的字节值。

**注意事项：**尽管任何试图在实现中引入侧信道漏洞的行为（例如在解析时基于秘密值做条件分支或索引内存）都会立即被 `rustc` 拒绝，但 Vest 并不提供关于抗侧信道性的形式化定理陈述，因为 Verus 无法直接刻画程序执行时间方面的性质。

此外，正如 [§1](#introduction) 所述，Vest 仅在 Rust 源码层面提供抗侧信道保证，我们仍需信任 `rustc` 不会引入破坏类型抽象的控制流或内存访问依赖。为 Rust 建立形式化代价语义 [19] 并实现保持恒定时间性质的编译器 [15, 23]，目前仍是一个开放问题。

## 5 Vest 的实现 {#vests-implementation}

VestLib 包含 10 个基础组合子、9 个高阶组合子以及 5 个派生组合子。每个组合子都配有规约、实现以及经形式化验证的正确性与安全性质，代码总计约 6,000 行 Verus 代码（规约、证明与可执行代码的比例约为 1:1:1）。值得一提的是，除了 Verus 之外，VestLib 不依赖任何外部 Rust 库，且每个组件都经过形式化验证，不存在未经验证的受信任实现组件。得益于精心设计的基于 trait 的组合子接口以及 Verus 卓越的验证性能，整个 VestLib 库的验证耗时不到 10 秒。

VestDSL 编译器共包含 5,807 行 Rust 代码（其中语法解析 1,240 行、细化与类型检查 1,442 行、代码生成 3,125 行）。作为一门独立语言，我们在 VestDSL 中内置了多项便于用户简洁精确定义格式的特性，包括基础宏系统、`choose` 构造的穷尽性检查、循环格式定义检测、枚举类型推断，以及针对依赖格式和参数化格式定义与调用的类型检查。为了让生成的数据类型具备良好的工程易用性，编译器完整保留用户指定的格式名、字段名和变体名，生成地道自然的 Rust 类型定义。

## 6 案例研究 {#case-studies}

我们通过三个真实案例来展示 Vest 的能力：比特币区块与交易格式、TLS 1.3 握手消息格式，以及 WebAssembly 二进制格式。之所以选择这三种格式，是因为它们在工业界应用广泛、结构复杂，且都服务于对性能与安全要求极高的场景。尽管此前已有针对这些格式的已验证 [50] 或部分验证 [21, 50] 的解析器与序列化器，我们将展示 Vest 不仅具备更强的表达能力，验证速度也快出数个数量级。

用 VestDSL 编写这些格式定义需要仔细研读现有规范文档，并在必要时进行微调以确保兼容。即便如此，若以代码行数这一粗略指标对比手写基线实现与 VestDSL 描述，仍能看出 VestDSL 带来了显著的生产力提升：手写比特币基线库约 2,000 行代码（VestDSL 仅约 67 行），TLS 基线约 7,000 行（VestDSL 为 500 行），WebAssembly 基线约 30,000 行（VestDSL 为 600 行）。

### 6.1 比特币区块与交易格式 {#bitcoin-block-and-transaction-formats}

比特币区块由区块头和数量可变的交易列表组成。区块头的解析与序列化相对简单，它是固定 80 字节的序列，其中每个字段都是 Vest 的内置格式：版本号（`u32`）、前一区块哈希（`[u8; 32]`）、Merkle 根（`[u8; 32]`）、时间戳（`u32`）、难度目标（`u32`）和随机数（`u32`）。相比之下，比特币交易格式要复杂得多，尤其是引入隔离见证（SegWit）扩展 [42] 之后——EverParse [50] 等先前工具无法开箱即用地处理它。

图 6 左侧展示了带 SegWit 扩展的比特币交易二进制结构及各字段说明。关键难点在于：`version` 字段之后包含一个可选的见证标志（witness flag），末尾则包含一个见证列表（witnesses），其是否存在及长度同时取决于见证标志和交易输入的数量。这种交错的数据依赖与变体格式混合在一起，使交易格式极难定义。

**比特币变长整数：**为了描述比特币交易格式，我们首先在 VestDSL 中添加一个基础格式 `btc_varint`，用于表示比特币的变长整数 [17]（其紧凑编码规则见图 7）。这类整数在交易中用于表示交易输入、输出和见证的数量。

除了在 `btc_varint_helper` 的内部数据类型与对应 Rust 整数类型之间添加一个自定义转换函数外，我们完全在 VestDSL 中实现了 `btc_varint`（如下方 `btc_varint_helper` 所示）。更重要的是，自定义转换同样采用 VestLib 组合子实现，从而确保 `btc_varint` 享有与其他 Vest 格式完全相同的正确性与安全保证。

```text
btc_varint_helper = {
    @tag: u8,
    rest: choose(@tag) {
        0..0xFC => empty,
        0xFD => u16 | 0xFD..0xFFFF,
        0xFE => u32 | 0x10000..0xFFFFFFFF,
        0xFF => u64 | 0x100000000..,
    },
}
```

**用 VestDSL 定义比特币交易格式：**有了 `btc_varint`，我们就可以在 VestDSL 中定义比特币交易格式，如图 6 所示。该格式的棘手之处在于可选的见证标志字段以及与之关联的见证数据。我们从 Bitcoin Wiki 的非形式化描述中提炼出三个微妙要点：第一，见证标志如果存在，必然是连续两个字节 `[0x00, 0x01]`；第二，以 `btc_varint` 编码的交易输入数量永远不会为零；第三，见证数量等于交易输入数量，且当见证标志缺失时，见证数据也会一并省略。

基于这三点，我们将比特币交易格式定义为两个子格式的分支选择：分别对应支持 SegWit 的新格式和不支持 SegWit 的旧格式。`tx` 解析器先解析 `u32` 类型的 `version`，再以 `btc_varint` 解析 `@txin_count`，最后依据 `@txin_count` 的取值在 SegWit 与非 SegWit 子格式之间做选择。

若 `@txin_count` 为 `0x00`，则选择 `tx_segwit`（此时 `0x00` 实际上被解释为见证标志的第一个字节）；否则选择 `tx_nonsegwit`。`tx_segwit` 包含见证标志的剩余字节、交易输入列表、交易输出列表、见证列表以及 `lock_time`；而 `tx_nonsegwit` 直接将交易输入数量作为参数传入，并省略见证列表。尤为重要的是，`tx_segwit` 中的 `txins` 和 `witnesses` 都以交易输入数 `@txin_count` 定界，恰好满足上述第三条约束。

| 大小（字节） | 数据类型 | 说明与备注 |
| :--- | :--- | :--- |
| `4` | `uint32_t` | 交易格式版本号（`version`） |
| `0/2` | 可选 `uint8_t[2]` | 见证标志（`flag`）；若存在则恒为 `0001`，表示这是一笔 SegWit 交易 |
| `1+` | `var_int` | `txin_count`，交易输入数量（> 0） |
| `41+` | `tx_in[]` | 1 个或多个交易输入组成的列表 |
| `1+` | `var_int` | `txout_count`，交易输出数量 |
| `9+` | `tx_out[]` | 1 个或多个交易输出组成的列表 |
| `0+` | `tx_witness[]` | 见证列表，每个 `tx_in` 对应 1 项；若无见证标志则省略 |
| `4` | `uint32_t` | 锁定时间，指定该交易解锁的区块高度或时间戳 |

```text
tx = {
    version: u32,
    @txin_count: btc_varint,
    rest: choose(@txin_count) {
        0x00 => tx_segwit,
        _ => tx_nonsegwit(@txin_count),
    },
}

tx_segwit = {
    const flag: u8 = 1,
    @txin_count: btc_varint,
    txins: [txin; @txin_count],
    @txout_count: btc_varint,
    txouts: [txout; @txout_count],
    witnesses: [witness; @txin_count],
    locktime: lock_time,
}

tx_nonsegwit(@txin_count: btc_varint) = {
    txins: [txin; @txin_count],
    @txout_count: btc_varint,
    txouts: [txout; @txout_count],
    locktime: lock_time,
}
```

*图 6：比特币交易格式。上方表格为 Bitcoin Wiki [18] 中的描述，下方代码为对应的 VestDSL 规约。*

| 大小（字节） | 格式 |
| :--- | :--- |
| `1` | 小于 `0xFD` 的 `uint8_t` |
| `3` | `0xFD` 后接取值在 `[0xFD, 0xFFFF]` 内的 `uint16_t` |
| `5` | `0xFE` 后接取值在 `[0x10000, 0xFFFFFFFF]` 内的 `uint32_t` |
| `9` | `0xFF` 后接大于 `0xFFFFFFFF` 的 `uint64_t` |

*图 7：比特币变长整数格式 [17]。小于 `0xFD` 的整数直接编码为 8 位整数；更大的整数则以 1 字节前缀标明整数长度，后接对应长度的（小端序）整数。*

### 6.2 TLS 1.3 握手消息 {#tls-13-handshake-messages}

TLS 1.3 是广泛部署的密码协议，通过为客户端与服务器间交换的数据提供机密性、完整性和真实性来保障互联网通信安全。TLS 1.3 的安全性高度依赖于底层二进制格式的正确实现，而这些格式分散定义在众多 RFC 文档之中 [14, 16, 29, 31, 39, 45, 47, 51, 60]。

至关重要的是，发送方序列化的高层消息必须与接收方解析得到的值完全一致——这正是 VestDSL 所生成的全部解析器与序列化器保证满足的互逆性质。本节重点介绍 TLS 1.3 握手消息中容易出现实现错误的关键结构，并展示 VestDSL 如何避免这些陷阱。

**处理标签、长度、值（TLV）格式：**TLV 格式在 TLS 1.3 握手消息中被广泛用于编码各类数据。每个 TLV 元素由类型（标签）标识符、数据长度和数据值本身组成。这种结构虽然灵活且易于扩展，但也容易引发诸如长度计算错误和嵌套 TLV 处理不当等隐患。

图 8 展示了 TLS 1.3 握手消息格式的 VestDSL 定义。`handshake` 解析器首先依次解析两个依赖字段：消息类型 `@msg_type`（类型为枚举格式 `handshake_type`）和长度 `@length`（类型为 3 字节无符号整数 `u24`）。随后，它从输入缓冲区中提取 `@length` 个字节作为 `payload`，并依据 `@msg_type` 使用 `choose` 构造去解析这段 `payload`（而非原始输入缓冲区）。

最关键的是，VestDSL 的 `>>=` 运算符严格保证选中的子格式必须*完全消费*整个 `payload` 字段，从而忠实遵守 RFC 要求。此外，由于 `>>=` 可以在子格式定义中层层嵌套，这一长度约束还会自动传递到任意层级的嵌套 TLV 消息之中。

```text
handshake = {
    @msg_type: handshake_type,
    @length: u24,
    payload: [u8; @length] >>= choose(@msg_type) {
        ClientHello => client_hello,
        ServerHello => sh_or_hrr,
        NewSessionTicket => new_session_ticket,
        EndOfEarlyData => empty,
        EncryptedExtensions => encrypted_extensions,
        Certificate => certificate,
        CertificateRequest => certificate_request,
        CertificateVerify => certificate_verify,
        Finished => finished(@length),
        KeyUpdate => key_update,
    },
}
```

*图 8：VestDSL 中的 TLS 1.3 握手消息定义。*

**处理隐式带标签联合体格式：**隐式带标签联合体的结构并非由紧邻的显式标签决定，而是由外部（或上下文）信息决定，因此很容易引发歧义和实现错误。例如，图 8 中的 `finished` 消息就是一个隐式带标签联合体，其具体格式取决于握手阶段协商出的哈希算法的摘要长度。利用 VestDSL 的参数化格式，我们可以轻松表达这一结构：

```text
finished(@size: digest_size) = choose(@size) {
    HashLegacy => [u8; 12],
    Sha256 => [u8; 32],
    Sha384 => [u8; 48],
    Sha512 => [u8; 64],
    _ => [u8; @size],
}
```

相比之下，EverParse [50] 等不支持参数化格式的工具，要么只能将隐式带标签联合体当作未解释的原始字节处理（相当于放弃解析该格式），要么必须采用*分阶段*解析——这既破坏了可组合性，又要求用户根据外部状态手工调用对应的解析器或序列化器。

### 6.3 WebAssembly 二进制格式 {#webassembly-binary-format}

WebAssembly（Wasm）[32] 是一种二进制指令格式，作为 C、C++ 和 Rust 等语言的可移植编译目标而设计。Wasm 兼顾快速解码、高效执行与安全隔离，非常适合在不可信环境中运行高性能应用。显而易见，这些优势的前提是其解码器和编码器实现本身必须安全、正确且高效——而这正是 Vest 所提供的保障。

**使用宏捕获通用模式：**官方 Wasm 二进制格式规范 [13] 使用包含“元变量”的文法规则来描述部分格式。例如，段（`section`）文法规则被定义为一个常量字节（段 ID），后接一个无符号整数和任意一段文法规则：

```text
section_N(B) ::= N:byte  size:u32  cont:B (∥B∥ = size)  |  ε
```

其中 `N` 可实例化为具体的字节常量，`B` 可实例化为任意恰好消费 `size` 字节的文法规则。由于 Wasm 规范包含超过 100 个格式定义，在 VestDSL 中手工展开这些元变量既繁琐又容易出错。为此，VestDSL 支持用户自定义宏，使我们能够直接照搬 Wasm 规范的结构。例如，上述 `section` 规则在 VestDSL 中只需几行即可定义并复用：

```text
macro section!(n, t) = {
    @size: wrap(u8 = n, u32),
    cont: [u8; @size] >>= t,
}

memsec = section!(5, mem)
globsec = section!(6, global)
expsec = section!(7, export)
...
```

**安全地定义变体格式：**Wasm 包含大量表示不同语言构造之间分支选择的变体格式。如 [§3.1](#a-language-for-defining-binary-formats) 和 [§4.1](#formal-correctness-of-binary-formats) 所述，`Choice` 和 `Opt` 这类变体格式只是*有条件安全*的。我们严格按照 Wasm 文档定义这些变体格式，并借助 Vest 验证生成的解析器与序列化器，从而反过来确认 Wasm 规范本身满足安全条件。

举例来说，Wasm 将 `valtype` 规则定义为 `numtype`、`reftype` 和 `vectype` 之间的选择（原文前句作 `funcref`），在 VestDSL 中通过 `choose` 构造表达。只有当 `numtype`、`reftype` 和 `vectype` 彼此*互不相交*时，生成的解析器与序列化器才是安全的。由于 Wasm 规范确实将三者定义为互不重叠的枚举，Verus 自动验证通过了 Vest 生成的不相交条件。

再如，上述所有实例化后的段在 Wasm 规范中都被定义为*可选*格式——也就是说，一个不含任何段的模块与一个包含全部段的模块都是合法的。这类格式只有在每个段都满足*产出性*（即非空）时才不会产生歧义。同样地，Wasm 规范规定只要段存在就必然非空（至少包含一个显式的段 ID），而 Vest 形式化地验证了这一性质。

**安全地省略已解析数据：**解码只是执行 Wasm 模块的第一步，因此为解析结果提供干净的数据类型接口至关重要，以便后续 Wasm 解释器或编译器使用。例如，导入描述格式 `importdesc` 是一个包含四种类型的带标签联合体，理想情况下应当解析为一个屏蔽掉底层标签字节、便于模式匹配的高层和类型：

```text
importdesc ::= 0x00 typeidx          importdesc ::= fun typeidx
             | 0x01 tabletype    =>               | tab tabletype
             | 0x02 memtype                       | mem memtype
             | 0x03 globaltype                    | glb globaltype
```

遗憾的是，现有的经验证二进制解析与序列化框架不支持*省略*已解析数据，只能把底层二进制格式的标签细节暴露给系统的其余部分。而在 Vest 中，我们可以把 `importdesc` 定义为四个被 `wrap` 包裹的子格式的选择，从而生成直观易用的 Rust `enum` 类型：

```text
importdesc = choose {
    Fun(wrap(u8 = 0, typeidx)),
    Tab(wrap(u8 = 1, tabletype)),
    Mem(wrap(u8 = 2, memtype)),
    Glb(wrap(u8 = 3, globaltype)),
}
```

```rust
enum Importdesc {
    Fun(Typeidx),
    Tab(Tabletype),
    Mem(Memtype),
    Glb(Globaltype),
}
```

关键在于，如果允许用户*任意*省略字段，就会引发格式歧义；因此 VestDSL 将数据省略严格限制在 `wrap` 构造之内，保证被省略的字段必然是编译期静态已知的常量值。如此一来，Vest 就能牢记被省略的字段，在序列化时为每个变体正确地写回对应的标签字节。

**局限：**Wasm 将结构化控制流指令（`block`、`loop` 和 `if`）表示为嵌套的递归格式。然而，直接解码这类递归结构可能消耗大量资源，甚至在处理中等规模的模块时就引发栈溢出 [4]。为此，我们沿用了现有 Wasm 二进制解析器 [4, 12] 的做法，将指令解析为扁平向量。

需要注意的一点是，操作码 `0x0B` 既用作控制流块的结束符，也用于标记整个指令流的结尾。由于 Vest 没有“栈计数器”的概念，无法直接校验嵌套指令的括号匹配合法性，因此我们通过一个预处理器在每段指令流前编码其长度。这一局限同样存在于早先的经验证 WebAssembly 解析器中，例如基于 EverParse [50] 的 vWasm [21]，它需要借助更为复杂的预处理器来处理指令。

## 7 评估 {#evaluation}

我们通过将 Vest 与现有解析器和序列化器进行对比，旨在回答以下两个问题：

- **Q1**：与当前最先进的已验证与未验证实现相比，Vest 生成的解析器和序列化器在运行性能上是否具有竞争力（[§7.1](#runtime-performance)）？
- **Q2**：与先前的经验证解析器和序列化器相比，Vest 的验证性能表现如何（[§7.2](#verification-performance)）？

所有实验均在一台配备 Intel Core i9-13950HX 处理器和 32 GiB 内存的机器上完成。为减少测量噪声，我们关闭了超线程，并将测试进程隔离绑定到一颗锁定在最高频率的性能核上运行。

### 7.1 运行性能 {#runtime-performance}

我们在三个案例上分别选取真实世界的基准数据集，评估 Vest 生成的解析器与序列化器性能：

- **Bitcoin 1K**：从比特币主链（撰写本文时共约 870,000 个区块）中均匀抽样的 1,000 个区块，总数据量约 670 MB。
- **TLS/Tranco**：向 Tranco 榜单 [40] 排名前 100 的热门域名发起 HTTPS 请求所记录的 TLS 连接握手过程。
- **PolyBenchC** [9]：经典的 Wasm 基准测试集 [32]，包含 30 个编译为 Wasm 的 C 程序。

我们在上述基准上将 Vest 与三个业界领先、经手工优化的 Rust 库进行对比：Rust Bitcoin [10]、Rustls [11] 以及（Cranelift [7] 所使用的）`wasmparser` [12]。所有基准测试均采用 Rust 的 Criterion 基准测试库 [8]，样本量设为 100，测量时间为 5 秒。由于 `wasmparser` 不提供序列化器，我们未对 WebAssembly 进行序列化性能对比。

另外需要注意的是，`wasmparser` 是一种惰性（lazy）解析器，它按 AST 节点逐个产生事件，而不直接返回完整的解析后 AST。尽管惰性解析在某些场景下有性能优势，但主流 Wasm 工具链通常仍需完整的 AST 以供后续编译或分析。因此，为了与 Vest 的及早（eager）解析器公平对比，我们基于 `wasmparser` 产出的事件构造出了完整的 AST。

| 基准项目 | 指标 | **Vest** | 基线实现 |
| :--- | :--- | ---: | ---: |
| **Bitcoin** | 解析（ms） | **253.6** | 593.9（RustBitcoin） |
| | 序列化（ms） | **252.1** | 93.7（RustBitcoin） |
| **TLS** | 解析（μs） | **76.6** | 95.7（Rustls） |
| | 序列化（μs） | **18.4** | 41.9（Rustls） |
| **WebAssembly** | 解析（ms） | **8.8** | 8.2（Cranelift） |

*图 9：Vest 与未经验证基线实现的运行性能对比（数值越小越好）。*

图 9 汇总了测试结果。Vest 生成的解析器性能与未经验证的基线相当，甚至更胜一筹：Vest 的比特币解析器比 Rust Bitcoin 快 2.3 倍以上；TLS 解析器比 Rustls 快 1.25 倍；WebAssembly 解析器与 Cranelift 的解析器性能相当。在序列化方面，Vest 同样颇具竞争力，速度达到 Rustls 的 2.3 倍，仅在比特币案例中慢于 Rust Bitcoin 2.7 倍。

Vest 的解析器之所以快于 Rustls 和 Rust Bitcoin，是因为它减少了数据拷贝和运行时检查（例如算术溢出检查、终止性检查以及大部分边界检查都已通过证明消除）。

在序列化方面，Vest 的 TLS 序列化器快于 Rustls，是因为它直接在预分配缓冲区中原地写入；而 Rustls 无法（可证明地）预先计算序列化输出的长度，只能每次分配新缓冲区并按需扩容。另一方面，Rust Bitcoin 的序列化器快于 Vest，则是因为它针对 SegWit 扩展中嵌套向量的数据结构做了手工优化。

### 7.2 验证性能 {#verification-performance}

除了运行性能，衡量 Vest 实用性的另一项关键指标是*验证性能*——即验证生成的解析器与序列化器实现所需的时间。它直接关系到使用 Vest 的开发效率：验证越快，开发者就越能及早发现问题，并更顺畅地迭代格式设计与证明。

我们将 Vest 的验证时间（图 10）与同样使用 EverParse 框架 [50] 编写的三个形式化验证实现进行对比：原始 EverParse 论文中的比特币与 TLS 格式，以及 vWasm [21] 中的 WebAssembly 格式。需要注意的是，EverParse 的比特币实现不支持 SegWit 扩展（而 Vest 支持），而 EverParse 同时验证了 TLS 1.2 与 1.3（Vest 仅验证 TLS 1.3）。

| 案例 | 代码行数（不含注释）：VestDSL | 代码行数：QD | 生成代码行数：Rust | 生成代码行数：C | 验证时间：**Vest** | 验证时间：EverParse |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Bitcoin** | 67 | 27 | 2,185 | 1,344 | **2.7 s** | 121 s |
| **TLS** | 502 | 919 | 17,425 | 192,229 | **43.9 s** | 4 h |
| **Wasm** | 569 | 501 | 16,836 | 45,402 | **52.7 s** | 29 m |

*图 10：Vest 案例研究统计。从左至右依次为：VestDSL 代码行数、QuackyDucky（QD，EverParse [50] 前端）代码行数、VestDSL 编译器生成的 Rust 代码总行数、QuackyDucky 生成的 C 代码总行数，以及 Verus 验证 Vest 生成代码与 F\* 验证 EverParse 生成代码的挂钟时间对比。*

在单线程下，Vest 同时验证解析器与序列化器的总耗时比 EverParse 的比特币解析器快 **44 倍**，比 EverParse 的 TLS 解析器快 **328 倍**，比 vWasm 的 WebAssembly 解析器快 **33 倍**。可见，Vest 将验证性能比先前工作提升了数个数量级。

Vest 之所以具备极快的验证速度，原因有三。第一，Vest 完全基于 Verus 实现，而 Verus 本身在设计时就高度重视验证性能。例如，借助 Rust 的所有权类型系统，Verus 省去了 Low\*（EverParse 用于构建零拷贝解析器的工具）等验证工具中繁重的堆推理与复杂的内存安全证明。

第二，Vest 基于 trait 的组合子设计（[§3.2](#a-compositional-combinator-library)）大幅减少了对高阶函数进行复杂量词推理的需求。再配合 Verus 有意克制的量词使用策略，SMT 查询的速度与稳定性均得到显著提升。

最后，VestDSL 编译器的设计同样功不可没。在 Vest 的早期版本中，我们发现随着组合子复杂度增加（例如深层嵌套的 `Choice` 组合子），Verus 的类型检查和验证性能急剧恶化，其根源在于组合子之间复杂的 trait 约束相互叠加。

为缓解这一问题，我们在 VestDSL 编译器中引入了一项优化：*递归地*将子组合子封装进一个不带 trait 约束的新组合子中。这一做法本质上缓存了 Rust 对子组合子的 trait 解析结果，同时加速了 Rust 类型检查器与 Verus 对生成代码的处理，使验证速度提升了 **60 倍以上**。

**可维护性与可扩展性：**最初，Vest 生成的解析器与序列化器在运行性能上远不如未经验证的工业级基线。这主要是因为早期为了专注于验证，我们在解析和序列化中都采用了拥有所有权（owned）的类型，虽然简化了形式推理，却带来了显著的内存开销。

随后，我们在两套接口上实现并验证了多项优化，在不牺牲任何正确性与安全性的前提下大幅提升了运行性能。得益于统一的组合子接口，每一项优化（连同实现与验证在内）通常只需一到两周的人力即可完成。

虽然全面评估可扩展性需要复杂的用户研究，但一个颇具说服力的实际例子是：在先前的验证框架 [50, 54] 中添加一个新组合子往往需要该框架的资深专家投入大量精力，而一名此前具备 Verus 经验但从未接触过 Vest 的研究生，仅凭借 VestLib 的组合子接口，就在不到 3 周时间内添加了 57 个面向特定项目的新组合子。

## 8 相关工作 {#related-work}

尽管工业界已有众多二进制格式解析器与序列化器生成工具 [1–3, 5, 30]，此处我们重点聚焦于经过形式化验证的框架，并将其特性与 Vest 进行对比。背景方面，EverParse [50] 和 EverParse3D [54] 基于 F\* [53] 的 Low\* [49] 子集并提取为 C 代码；Narcissus [25] 在 Coq [55] 中验证，Comparse [59] 在 F\* 中验证，两者均提取为 OCaml 代码；van Geest 与 Swierstra（vGS）[57] 使用 Agda [22] 进行验证并提取为 Haskell 代码。相比之下，Vest 直接生成带有 Verus [38] 注解的 Rust 代码。所有这些框架都生成解析器，且除 EverParse3D 外也都生成序列化器。

下面我们从各框架普遍关注、且对构建高表达力安全解析器与序列化器至关重要的维度展开比较，图 11 汇总了对比结果。

| 特性 | **Vest（本文）** | EverParse [50] | 3D [54] | Comparse [59] | Narcissus [25] | vGS [57] |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 解析 + 序列化 | ● | ● | ◐ | ● | ● | ● |
| 独立 DSL | ● | ● | ● | ◐ | ◐ | ○ |
| 数据依赖 | ● | ◐ | ● | ● | ● | ● |
| 参数化格式 | ● | ○ | ◐ | ● | ○ | ● |
| 重复结构 | ● | ● | ◐ | ◐ | ◐ | ◐ |
| 变体格式 | ● | ◐ | ◐ | ◐ | ◐ | ◐ |
| 不可延展性 | ● | ● | ● | ● | ○ | ○ |
| 无歧义性 | ● | ● | ○ | ● | ● | ● |
| 高性能执行 | ● | ● | ● | ○ | ○ | ○ |
| 快速验证 | ● | ○ | ○ | ● | ● | ● |
| 无双重读取 | ○ | ○ | ● | ○ | ○ | ○ |
| 抗侧信道 | ● | ○ | ○ | ○ | ○ | ○ |

*图 11：Vest 与其他经验证框架的对比。● 表示提供，○ 表示不提供，◐ 表示部分提供。*

**DSL：**Narcissus 和 Comparse 没有提供专用 DSL，而是将格式描述嵌入证明助手中，要求用户掌握大量特定于该证明助手的语法。这类嵌入式 DSL 通常也比 VestDSL 更为冗长——例如描述 TLS 1.3 时，Vest 仅需约 500 行代码，而 Comparse 需要约 1,000 行。

**依赖格式：**EverParse 的格式定义 DSL 对数据依赖的支持有限，例如联合体的标签必须紧邻其前，无法处理交错的数据依赖。不过其底层的 LowParse 库确实支持任意复杂的数据依赖（通过类似的依赖对组合子），而 EverParse3D 利用了这一能力。

**参数化格式：**EverParse 和 Narcissus 完全不支持参数化格式，而 EverParse3D 仅支持值参数化格式（例如用于隐式带标签联合体的“casetypes”）。具体来说，EverParse3D 只为每种格式生成*校验器*（validator），需要用户额外编写命令式*动作*来提取解析数据；相比之下，Vest 直接生成完整的解析器。

两者的取舍在于：EverParse3D 对解析过程提供了更细粒度的控制（例如避免不必要的内存分配），而 Vest 对参数化格式的支持更全面（允许所有格式定义之间建立相互依赖），只是在底层控制上略少一分灵活。

**重复格式：**只有 Vest 和 EverParse 同时支持按长度定界与按计数定界的重复结构；其余框架仅支持按长度定界的重复。

**变体格式：**只有 Vest 以完全通用的方式支持 `Choice` 和 `Opt` 格式，即通过 [§4.1](#formal-correctness-of-binary-formats) 中的不相交引理与产出性引理将其有条件安全性形式化。Comparse 在讨论二进制格式的数学关系时简要提及了不相交性与非空性（与产出性相关），但并未将其形式化地关联到具体的解析器与序列化器。EverParse 与 EverParse3D 底层的 LowParse 库也有“非零字节”解析器种类的概念（类似于我们的产出性条件），但并未将其与序列化器联系起来。

其他框架仅支持受限形式的变体格式。例如，EverParse 和 Comparse 都依赖 F\* 内置的依赖类型和 `match` 语句来编码带标签联合体。这导致两个后果：（1）它们无法表达无标签联合体（的安全子集）；（2）它们缺乏针对变体格式的可组合验证。Vest 的 `Choice` 组合子可以模块化地逐对构造变体证明，而 EverParse 与 Comparse 则需要为每种不同的变体格式生成特设的 `match` 语句，这也往往会拖慢验证速度。

**不可延展性与无歧义性：**Vest、Comparse 和 EverParse 都证明了解析器与序列化器的双向互逆性质。EverParse3D 因为只支持解析器，所以仅证明了不可延展性（往返定理的一个方向）；而 Narcissus 和 vGS 仅证明了无歧义性。公平地说，不可延展性本来就不是 Narcissus 的目标，因为它的设计初衷是支持像 Protobuf 这样的非确定性格式。

**高速执行与快速验证：**只有 Vest 同时实现了高性能的执行代码与高速的形式化验证。

**高级安全性质：**只有 EverParse3D 保证了无双重读取（double-fetch freedom，在并发场景中非常有用）；而只有 Vest 提供了基础数字侧信道防护能力。

## 9 讨论与未来工作 {#discussion-and-future-work}

**安全启示：**解析器和序列化器历来是安全漏洞的重灾区。Vest 首次证明，即便不具备形式化方法专业背景，程序员也能高效地开发出可证明安全（包含抗侧信道能力）、高性能且易于使用的解析器与序列化器。

Vest 之所以能兼顾这些彼此冲突的目标，在于我们用 Rust 实现了符合工程习惯的高性能零拷贝解析器与原地序列化器，用 Verus 对其安全性质进行了形式化验证，通过基于 trait 的组合子高效地复用实现与证明，并借由非专家也能轻松上手的 VestDSL 向外暴露这些能力。

**验证启示：**在开发 Vest 的过程中，我们深刻体会到，形式化验证不仅是一种为程序赋予可证明正确性与安全性的工具，也是指导高质量软件设计的强大助力。例如，在编写和验证 `Opt` 与 `Choice` 组合子时，我们发现如果不对组合子的参数施加限制，往返定理根本无法证出，这促使我们形式化定义了互不相交性与产出性（[§4.1](#formal-correctness-of-binary-formats)）。

同样地，在证明 `AndThen(A, B)` 组合子的安全性质时，我们发现 `A` 和 `B` 必须始终消费完全相同的字节数（[§3.1](#a-language-for-defining-binary-formats)）。相比之下，未经验证的框架 [3] 往往对组合子不加任何限制，埋下了只能在运行时暴露的歧义和意外行为隐患。

此外，由于我们基于 trait 的接口（[§3.2](#a-compositional-combinator-library)）支持“编写规约、实现代码、完成验证”工作流的快速迭代，我们得以高效地为组合子开发并验证各种优化。例如，通过加强解析与序列化的前置条件和后置条件，我们以可证明的方式消除了绝大多数运行时检查（如边界检查、算术溢出检查、终止性检查等），使实现不仅比未经验证的框架 [3] 更简洁，运行速度也更快。

**未来工作：**尽管 Vest 的表达能力严格强于正则文法（依赖组合子与变体组合子引入了上下文相关性与前瞻能力），足以覆盖现实中大量复杂格式，但它无法涵盖任意格式（那需要图灵机级别的能力）。加入对递归定义的支持 [20] 后，Vest 的表达能力将与基于 PEG 与 CFG 的解析器生成器相当，不过递归定义在安全关键格式中并不多见，因为它们可能让攻击者控制栈内存用量。

其他未来方向包括：扩展 Vest 以支持位级精确（bit-precise）格式 [20, 33]，从而生成更紧凑高效的解析器与序列化器；支持流式格式，实现对大型数据流的增量解析 [34]；以及探索安全支持可延展（malleable）格式的方法 [58]。

## 伦理考量 {#ethical-considerations}

本研究探讨如何利用形式化验证提升解析器与序列化器的正确性与安全性，因此不涉及重大的伦理隐患。研究过程中未在公开软件中发现新的攻击方法或安全漏洞。

## 开放科学政策 {#open-science-policy}

Vest 的完整实现（[§5](#vests-implementation)）及配套案例研究（[§6](#case-studies)）已在开源仓库中公开发布：<https://github.com/secure-foundations/vest>。此外，Vest 评估制品的永久链接可访问：<https://doi.org/10.5281/zenodo.15611769>。

## 致谢 {#acknowledgements}

本研究部分受美国国家科学基金会（NSF）项目 2224279、AFRL 与 DARPA 协议 FA8750-24-9-1000 以及卡内基梅隆大学 CyLab 未来企业安全计划（FutureEnterprise@CyLab）资助。Pratap Singh 亦获 NSF 研究生研究奖学金项目 DGE2140739 资助。

我们感谢匿名审稿人提供的宝贵意见与建议；感谢 Chris Hawblitzel 及 Verus 团队其余成员在 Verus 相关问题上（尤其是开发 VestLib 期间）持续给予的支持与反馈；同时也感谢 Nikhil Swamy 和 Tahina Ramananandro 帮助我们深入理解 EverParse 与 EverParse3D 的相关性质。

## 附录 A：详细 Trait 定义 {#detailed-trait-definitions}

在真实系统中，二进制格式解析器与序列化器属于性能关键组件，需要使用高效且可控的底层系统编程语言来实现。在 VestLib 中，我们之所以选择 Rust，正是看重它兼顾高层抽象、底层控制与强安全保证的特质。

图 12 展示了我们三个核心 trait 的详细定义。`Combinator` 和 `SpecCombinator` 均包含一个表示格式内部数据类型的关联类型 `Type`，以及一对 `parse` 和 `serialize` 函数（规约函数前缀简写为 `s_`）。对于 `Combinator`，其关联类型是组合子实际解析和序列化的具体数据类型（例如所有字节组合子对应 `&[u8]`，重复组合子对应 `Vec<T>`）；而对于 `SpecCombinator`，对应的关联类型则是该数据类型的数学视图（例如字节组合子对应 `Seq<u8>`，重复组合子对应 `Seq<T>`）。

`SecureCombinator` 扩展了 `SpecCombinator`，增加了一组经形式化证明的性质，用于确保组合子受信任规约的正确性与安全性。如 [§3.2](#a-compositional-combinator-library) 所述，`Combinator` 上的 trait 约束 `Self: View` 与 `Self::V: SecureCombinator<Type = <Self::Type as View>::V>` 确保每个组合子都拥有一个视图，且该视图必须是一个具有相同内部数据类型（在视图意义下）的 `SecureCombinator`。

值得注意的是，`Combinator` trait 对两个类型参数 `I` 和 `O` 做了泛型化，分别代表输入缓冲区类型与输出缓冲区类型。`I` 和 `O` 分别受 `VestInput` 和 `VestOutput` 这两个 trait 约束，其定义见图 13。`VestInput` 与 `VestOutput` 为输入和输出缓冲区定义了统一接口，Rust 内置的缓冲区类型（如 `&[u8]`、`Rc<Vec<u8>>` 等）或自定义缓冲区类型均可实现它们。

例如，VestLib 用户可以将 `Combinator<I, O>` 中的输入、输出缓冲区类型分别实例化为 `&[u8]` 和 `Vec<u8>`。如 [§4.2](#side-channel-security) 所述，`VestInput` 和 `VestOutput` 正是通过类型抽象实现抗侧信道安全保证的关键所在。我们还定义了子 trait `VestPublicInput` 与 `VestPublicOutput`，它们扩展了 `VestInput` 和 `VestOutput` 以允许完全公开地访问字节内容，供整数等必须读取或操作具体字节值的组合子使用。

为了更直观地说明，我们以最常见的使用场景——在公开字节上使用 `VestPublicInput` 与 `VestPublicOutput`——为例，给出特化后的 `parse` 和 `serialize` 签名：

- `parse: &[u8] -> PResult<T>`
- `serialize: (&T, &mut Vec<u8>, usize) -> SResult<usize>`

其中 `T` 表示格式的内部数据类型。`parse` 函数接收一个字节切片，返回一个 `Result`，成功时包含已消费字节数与 `T` 类型解析值的二元组，失败时返回错误。`serialize` 函数接收指向 `T` 类型值的不可变引用、目标字节向量的可变引用以及写入偏移量，返回一个 `Result`，成功时返回写入的字节数，失败时返回错误。`Result` 是一个包含 `Ok` 和 `Err` 两个变体的和类型，分别表示解析与序列化操作的成功或失败。

尤为重要的是，`parse` 函数操作的是引用类型的输入缓冲区（`&[u8]`），而解析得到的值往往直接借用自该输入缓冲区。这一设计确保解析过程尽可能实现零拷贝与零分配，即无需复制缓冲区内容或分配新内存即可完成解析。

唯一的例外是当格式包含动态数量元素的重复结构时，解析器需要分配一个向量来存放解析出的元素（不过向量中的各个元素本身依然借用自输入缓冲区）。另一方面，`serialize` 函数操作预分配的输出向量缓冲区，并将序列化字节原地写入其中，从而避免了序列化过程中的堆内存分配开销。

```rust
type PResult<Type> = Result<(usize, Type), Error>;
type SResult<Type> = Result<Type, Error>;

/// The specification (view) of an implementation combinator.
trait SpecCombinator {
    /// The view of [Combinator::Result].
    type Type;

    spec fn s_parse(self, s: Seq<u8>) -> PResult<Self::Type>;
    spec fn s_serialize(self, v: Self::Type) -> Seq<u8>;
}

/// The properties of a secure combinator.
trait SecureCombinator: SpecCombinator {
    proof fn theorem_serialize_parse_rt(&self, v: Self::Type)
        ensures
            self.s_parse(self.s_serialize(v)) ==
                Ok((self.s_serialize(v).len(), v))
    ;
    proof fn theorem_parse_serialize_rt(&self, b: Seq<u8>)
        ensures
            self.s_parse(b) matches Ok((n, v)) ==>
                self.s_serialize(v) == b[..n]
    ;
    // More lemmas and corollaries...
}

/// Implementation for parser and serializer combinators.
trait Combinator<I, O> where Self: View,
    I: VestInput, O: VestOutput<I>,
    // A combinator's view must be a [SecureCombinator].
    Self::V: SecureCombinator<Type = <Self::Type as View>::V>,
{
    /// The output type of parsing.
    type Type: View;

    /// The input type of serialization.
    type SType: View<V = Self::Type::V>;

    exec fn parse(&self, input: I) -> (r: PResult<Self::Type>)
        ensures
            r matches Ok((n, v)) ==>
                self@.s_parse(input@) == Ok((n, v@)),
            r is Err ==> self@.s_parse(input@) is Err
    ;

    exec fn serialize(&self, v: Self::Type, buf: &mut O,
                      pos: usize) -> (r: SResult<usize>)
        ensures
            buf@.len() == old(buf)@.len(),
            r matches Ok(n) ==> self@.s_serialize(v@).len() == n &&
                buf@ == splice(old(buf)@, pos, self@.s_serialize(v@))
    ;
}
```

*图 12：VestLib 中 `Combinator`、`SpecCombinator` 与 `SecureCombinator` trait 的定义（简化版）。`matches` 是 Verus `spec` 模式下的关键字，用于检查某个值是否匹配指定模式；`@` 是 `.view()` 的语法糖；`splice` 是一个 `spec` 模式函数，用于将一段字节序列插入另一段字节序列的指定位置。*

```rust
trait VestInput {
    fn len(&self) -> (res: usize);
    fn subrange(&self, i: usize, j: usize) -> (res: Self);
}

trait VestOutput<I> {
    fn len(&self) -> (res: usize);
    fn set_range(&mut self, i: usize, input: &I);
}

trait VestPublicInput: VestInput {
    fn as_byte_slice(&self) -> (res: &[u8]);
}

trait VestPublicOutput<I>: VestOutput<I> {
    fn set_byte_range(&mut self, i: usize, input: &[u8]);
}

/// Implementations for common buffer types
impl<'a> VestInput for &'a [u8] {
    fn len(&self) -> usize {
        <[u8]>::len(self)
    }
    fn subrange(&self, i: usize, j: usize) -> &'a [u8] {
        slice_subrange(*self, i, j) /// Verus primitive
    }
}

impl<'a> VestPublicInput for &'a [u8] {
    fn as_byte_slice(&self) -> &[u8] {
        *self
    }
}

impl<I: VestPublicInput> VestOutput<I> for Vec<u8> {
    fn len(&self) -> usize {
        Vec::len(self)
    }
    fn set_range(&mut self, i: usize, input: &I) {
        /// Verus primitive on slices
        set_range(self, i, input.as_byte_slice());
    }
}

impl<I: VestPublicInput> VestPublicOutput<I> for Vec<u8> {
    fn set_byte(&mut self, i: usize, value: u8) {
        self.set(i, value); /// Equivalent to self[i] = value
    }
    fn set_byte_range(&mut self, i: usize, input: &[u8]) {
        /// Derived function, loops over indices
        set_range(self, i, input);
    }
}
```

*图 13：`VestInput`、`VestOutput`、`VestPublicInput` 与 `VestPublicOutput` trait 的定义。为简洁起见，略去了强制保证实现正确性的 Verus 规约等细节。*

## 参考文献 {#references}

1. Construct 2.10. <https://github.com/construct/construct>.
2. Hammer. <https://github.com/abiggerhammer/hammer>.
3. nom, eating data byte by byte. <https://github.com/rust-bakery/nom>.
4. wasmbin. <https://github.com/RReverser/wasmbin>.
5. What is BinData? <https://github.com/dmendel/bindata>.
6. CVE-2021-24119 (mbedTLS base64 PEM side-channel vulnerability). <https://nvd.nist.gov/vuln/detail/CVE-2021-24119>, July 2021.
7. Cranelift. <https://cranelift.dev/>, 2024.
8. Criterion.rs. <https://github.com/bheisler/criterion.rs>, 2024.
9. Polybench/c. <https://github.com/MatthiasJReisinger/PolyBenchC-4.2.1>, 2024.
10. Rust bitcoin. <https://github.com/rust-bitcoin/rust-bitcoin>, 2024.
11. Rustls. <https://github.com/rustls/rustls>, 2024.
12. wasmparser. <https://github.com/bytecodealliance/wasmparser>, 2024.
13. WebAssembly binary format. <https://webassembly.github.io/spec/core/binary/>, 2024.
14. D. E. E. 3rd. Transport Layer Security (TLS) Extensions: Extension Definitions. RFC 6066, Jan. 2011.
15. G. Barthe, S. Blazy, B. Grégoire, R. Hutin, V. Laporte, D. Pichardie, and A. Trieu. Formal verification of a constant-time preserving C compiler. *Proceedings of the ACM on Programming Languages*, 4(POPL):1–30, 2019.
16. K. Bhargavan, A. Delignat-Lavaud, A. Pironti, A. Langley, and M. Ray. Transport Layer Security (TLS) Session Hash and Extended Master Secret Extension. RFC 7627, Sept. 2015.
17. Bitcoin Wiki. Protocol documentation: Variable length integer. <https://en.bitcoin.it/wiki/Protocol_documentation#Variable_length_integer>. Accessed January, 2025.
18. Bitcoin Wiki. Transaction. <https://en.bitcoin.it/wiki/Transaction>. Accessed January, 2025.
19. G. E. Blelloch and J. Greiner. A provable time and space efficient implementation of NESL. *ACM SIGPLAN Notices*, 31(6):213–225, 1996.
20. C. Bormann and P. Hoffman. Concise Binary Object Representation (CBOR). RFC 8949, Dec. 2020.
21. J. Bosamiya, W. S. Lim, and B. Parno. Provably-safe multilingual software sandboxing using WebAssembly. In *Proceedings of the USENIX Security Symposium*, August 2022.
22. A. Bove, P. Dybjer, and U. Norell. A brief overview of Agda — a functional language with dependent types. In *Proceedings of the International Conference on Theorem Proving in Higher Order Logics*, 2009.
23. S. Cauligi, G. Soeller, F. Brown, B. Johannesmeyer, Y. Huang, R. Jhala, and D. Stefan. FaCT: A flexible, constant-time programming language. In *2017 IEEE Cybersecurity Development (SecDev)*, pages 69–76. IEEE, 2017.
24. S. Chong and A. C. Myers. Security policies for downgrading. In *Proceedings of the 11th ACM Conference on Computer and Communications Security*, pages 198–209, 2004.
25. B. Delaware, S. Suriyakarn, C. Pit-Claudel, Q. Ye, and A. Chlipala. Narcissus: correct-by-construction derivation of decoders and encoders from binary formats. *Proceedings of the ACM on Programming Languages*, 3(ICFP):1–29, 2019.
26. A. Delignat-Lavaud. RSA signature forgery attack in NSS due to incorrect parsing of ASN.1 encoded DigestInfo. MITRE CVE-2014-1569, Sept. 2014.
27. Z. Durumeric, F. Li, J. Kasten, J. Amann, J. Beekman, M. Payer, N. Weaver, D. Adrian, V. Paxson, M. Bailey, and J. A. Halderman. The matter of Heartbleed. In *Proceedings of the Internet Measurement Conference (IMC)*, 2014.
28. R. Frost and J. Launchbury. Constructing natural language interpreters in a lazy functional language. *Comput. J.*, 32(2):108–121, Apr. 1989.
29. D. K. Gillmor. Negotiated Finite Field Diffie-Hellman Ephemeral Parameters for Transport Layer Security (TLS). RFC 7919, Aug. 2016.
30. Google. Wuffs. <https://github.com/google/wuffs>.
31. P. Gutmann. Encrypt-then-MAC for Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS). RFC 7366, Sept. 2014.
32. A. Haas, A. Rossberg, D. L. Schuff, B. L. Titzer, M. Holman, D. Gohman, L. Wagner, A. Zakai, and J. Bastien. Bringing the Web up to speed with WebAssembly. *SIGPLAN Not.*, 52(6):185–200, June 2017.
33. International Telecommunications Union. Information technology - ASN.1 encoding rules: Specification of basic encoding rules (BER), canonical encoding rules (CER) and distinguished encoding rules (DER). <https://www.itu.int/rec/T-REC-X.690/en>. Accessed May, 2025.
34. ISO/TC 171/SC2. ISO 32000-2:2020 (PDF 2.0). International Standard ISO 32000-2:2020, International Organization for Standardization, 2020.
35. S. Klabnik and C. Nichols. *The Rust Programming Language*. No Starch Press, USA, 2018.
36. A. Langley. A Transport Layer Security (TLS) ClientHello Padding Extension. Internet-Draft draft-ietf-tls-rfc8446bis-11, Internet Engineering Task Force, Oct. 2015.
37. A. Lattuada, T. Hance, J. Bosamiya, M. Brun, C. Cho, H. LeBlanc, P. Srinivasan, R. Achermann, T. Chajed, C. Hawblitzel, J. Howell, J. Lorch, O. Padon, and B. Parno. Verus: A practical foundation for systems verification. In *Proceedings of the ACM Symposium on Operating Systems Principles (SOSP)*, November 2024.
38. A. Lattuada, T. Hance, C. Cho, M. Brun, I. Subasinghe, Y. Zhou, J. Howell, B. Parno, and C. Hawblitzel. Verus: Verifying Rust programs using linear ghost types. In *Proceedings of the ACM Conference on Object-Oriented Programming Systems, Languages, and Applications (OOPSLA)*, October 2023.
39. B. Laurie, A. Langley, and E. Kasper. Certificate Transparency. RFC 6962, June 2013.
40. V. Le Pochat, T. Van Goethem, S. Tajalizadehkhoob, M. Korczyński, and W. Joosen. Tranco: A research-oriented top sites ranking hardened against manipulation. In *Proceedings of the 26th Annual Network and Distributed System Security Symposium (NDSS 2019)*, Feb. 2019.
41. Z. Lin, M. McLoughlin, P. Singh, R. Brennan-Jones, P. Hitchcox, J. Gancher, and B. Parno. Towards practical, end-to-end formally verified X.509 certificate validators with Verdict. In *Proceedings of the USENIX Security Symposium*, Aug. 2025.
42. E. Lombrozo, J. Lau, and P. Wuille. BIP 141: Segregated Witness (Consensus Layer). <https://github.com/bitcoin/bips/blob/master/bip-0141.mediawiki>, Dec. 2015.
43. N. D. Matsakis and F. S. Klock. The Rust language. *Ada Lett.*, 34(3):103–104, Oct. 2014.
44. N. Mavrogiannopoulos, F. Vercauteren, V. Velichkov, and B. Preneel. A cross-protocol attack on the TLS protocol. In *Proceedings of the ACM Conference on Computer and Communications Security (CCS)*, 2012.
45. D. McGrew and E. Rescorla. Datagram Transport Layer Security (DTLS) Extension to Establish Keys for the Secure Real-time Transport Protocol (SRTP). RFC 5764, May 2010.
46. MITRE. 2024 CWE Top 25 Most Dangerous Software Weaknesses. <https://cwe.mitre.org/top25/archive/2024/2024_cwe_top25.html>. Accessed January, 2025.
47. B. Moeller, N. Bolyard, V. Gupta, S. Blake-Wilson, and C. Hawk. Elliptic Curve Cryptography (ECC) Cipher Suites for Transport Layer Security (TLS). RFC 4492, May 2006.
48. S. Owens, J. Reppy, and A. Turon. Regular-expression derivatives re-examined. *Journal of Functional Programming*, 19(2):173–190, 2009.
49. J. Protzenko, J.-K. Zinzindohoué, A. Rastogi, T. Ramananandro, P. Wang, S. Zanella-Béguelin, A. Delignat-Lavaud, C. Hritcu, K. Bhargavan, C. Fournet, and N. Swamy. Verified low-level programming embedded in F\*. *PACMPL*, 1(ICFP), Sept. 2017.
50. T. Ramananandro, A. Delignat-Lavaud, C. Fournet, N. Swamy, T. Chajed, N. Kobeissi, and J. Protzenko. EverParse: Verified secure zero-copy parsers for authenticated message formats. In *Proceedings of the USENIX Security Symposium*, Aug. 2019.
51. E. Rescorla. The Transport Layer Security (TLS) Protocol Version 1.3. Internet-Draft draft-ietf-tls-rfc8446bis-11, Internet Engineering Task Force, Sept. 2024. Work in Progress.
52. P. Singh, J. Gancher, and B. Parno. OwlC: Compiling security protocols to verified, secure, high-performance libraries. In *Proceedings of the USENIX Security Symposium*, Aug. 2025.
53. N. Swamy, C. Hrițcu, C. Keller, A. Rastogi, A. Delignat-Lavaud, S. Forest, K. Bhargavan, C. Fournet, P.-Y. Strub, M. Kohlweiss, J.-K. Zinzindohoué, and S. Zanella-Béguelin. Dependent types and multi-monadic effects in F\*. In *Proceedings of the ACM POPL*, 2016.
54. N. Swamy, T. Ramananandro, A. Rastogi, I. Spiridonova, H. Ni, D. Malloy, J. Vazquez, M. Tang, O. Cardona, and A. Gupta. Hardening attack surfaces with formally proven binary format parsers. In *Proceedings of the 43rd ACM SIGPLAN International Conference on Programming Language Design and Implementation (PLDI)*, pages 31–45, 2022.
55. The Coq Development Team. *The Coq Proof Assistant Reference Manual*, version 8.7, Oct. 2017.
56. F. Tramèr, D. Boneh, and K. G. Paterson. Remote side-channel attacks on anonymous transactions. In *Proceedings of the 29th USENIX Security Symposium (SEC'20)*, 2020. USENIX Association.
57. M. van Geest and W. Swierstra. Generic packet descriptions: verified parsing and pretty printing of low-level data. In *Proceedings of the 2nd ACM SIGPLAN International Workshop on Type-Driven Development (TyDe 2017)*, pages 30–40, 2017. ACM.
58. K. Varda. Protocol buffers. <https://developers.google.com/protocol-buffers/>, 2008.
59. T. Wallez, J. Protzenko, and K. Bhargavan. Comparse: Provably secure formats for cryptographic protocols. In *Proceedings of the 2023 ACM SIGSAC Conference on Computer and Communications Security (CCS '23)*, pages 564–578, 2023. ACM.
60. P. Wouters, H. Tschofenig, J. I. Gilmore, S. Weiler, and T. Kivinen. Using Raw Public Keys in Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS). RFC 7250, June 2014.
61. P. Wuille. BIP 62: Dealing with malleability. <https://bips.dev/62/>, Mar. 2014.
62. J. K. Zinzindohoué, K. Bhargavan, J. Protzenko, and B. Beurdouche. HACL\*: A verified modern cryptographic library. In *Proceedings of the ACM Conference on Computer and Communications Security (CCS)*, 2017.

## 脚注 {#footnotes}

[^1]: Vest 及其三个案例研究均已公开，参见 <https://github.com/secure-foundations/vest>。

[^2]: 小型基础类型（如 `u32`，保存引用反而比直接拷贝占用更多内存）会直接拷贝到结果数据类型中。

[^3]: Vest 不使用 `unsafe` Rust。
