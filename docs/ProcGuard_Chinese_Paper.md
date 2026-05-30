# TraceCourt：基于程序、证据与法条 Trace 的 Proof-Carrying 多智能体法庭模拟

## 摘要

基于大语言模型的法庭模拟系统能够自动生成较为完整的庭审记录，为法律教育和辅助训练提供了新的可能。然而，现有系统主要强调角色扮演流畅性和庭审流程完整性，对事实根据、法律引用有效性以及程序合法性的显式控制仍然不足。在法律场景中，这一问题具有高风险：模型可能生成表面真实的庭审记录，却引入未被证据支持的赔偿、谅解、自首等从轻情节，引用无法核验的法律依据，或者在法庭调查阶段提出诱导性问题。本文提出 TraceCourt，一个面向多智能体法庭模拟的 proof-carrying 生成框架。TraceCourt 将庭审文本转化为由程序、证据事实和法律依据构成的可验证 trace graph，并在 SimCourt 上实现为轻量级 ProcGuard 模块。该模块包括五阶段程序状态机、法律引用规范化与核验、事实 grounded 监测、诱导性讯问检测，以及宣判前的 verified judgment brief。我们在 50 份已有 SimCourt 模拟庭审记录上进行离线审计，发现 1367 条可核验法条 trace、509 条不可核验法条 trace、1193 条已 grounded 事实 trace、114 条新引入关键事实 trace。这表明，现有法庭模拟虽然具有较好的流程完整性，但法律可验证性仍是核心瓶颈。TraceCourt 通过向审判长提供可核验裁判基底，有望同时提升庭审过程质量和法律判决预测性能。

## 1. 引言

模拟法庭长期用于法律教学、法律职业训练和庭审推理训练。传统模拟法庭依赖专业教师、律师、法官或学生参与，成本高且难以规模化。近年来，大语言模型智能体为自动化模拟法庭提供了新的路径。SimCourt 是这一方向的代表工作之一，它基于中国刑事庭审流程构建五阶段模拟框架，并设置审判长、公诉人、辩护人、被告人和书记员等角色智能体。

但是，法庭模拟不应只追求“像庭审”。在法律场景中，一份庭审记录是否可用，取决于它是否遵循程序、是否基于证据、是否正确引用法律。现有 SimCourt 已经在流程完整性上取得进展，但原论文也指出，系统仍存在审判长合法性控制不足、公诉人讯问合规性不稳定、法律引用和推理不够稳定等问题。这些不足不能简单依靠更长提示词解决，因为它们本质上是“可验证性”问题。

本文提出 TraceCourt。其基本思想是将法庭模拟从自由文本生成转化为 proof-carrying constrained generation：每个关键事实、法律引用和程序事件都应携带可机器检查的 trace。若一个事实来自案件材料或前序庭审记录，它应被标记为 grounded；若一个法条可在本地法条库中命中，它应被标记为 verified；若一个程序阶段缺失，则应被显式记录。

本文贡献如下：

1. 提出 proof-carrying 多智能体法庭模拟范式，将程序、证据和法条统一到 evidence-law trace graph 中。
2. 在 SimCourt 上实现轻量级 ProcGuard 模块，支持离线审计、运行时 advisory 提示、风险发言 revise 和宣判前 verified brief。
3. 基于 50 份已有庭审记录进行离线审计，证明当前庭审模拟存在大量可验证性风险，为后续性能提升提供明确误差通道。
4. 提出可投稿 CCF-A 的完整实验设计：比较原始 SimCourt、advisory TraceCourt、revise TraceCourt、verified-brief-only 和 full TraceCourt。

## 2. 方法

### 2.1 总体框架

TraceCourt 包裹在原 SimCourt 生成循环外部，不改变原有智能体架构。它在三个位置发挥作用：

1. 生成前：根据当前角色和庭审阶段注入程序合法性提示；
2. 生成后：审计候选发言，如发现高风险项则要求模型重写一次；
3. 宣判前：构造 verified judgment brief，向审判长提供可核验裁判基底。

这种设计保留了 SimCourt 的五阶段庭审模拟优势，同时增加了可验证控制层。

### 2.2 程序 Trace

TraceCourt 将中国刑事庭审表示为五个有序状态：

1. 庭审准备；
2. 法庭调查；
3. 举证质证；
4. 法庭辩论；
5. 被告人陈述与宣判。

系统检查阶段是否齐全、顺序是否回退，并检测最低限度程序标记，例如权利告知、回避询问、质证、最后陈述等。这直接对应审判长程序控制能力。

### 2.3 Evidence-Law Trace Graph

TraceCourt 将庭审记录从普通文本转化为 trace graph。当前实现包含四类 trace：

| Trace 类型 | 示例 | 状态 |
|---|---|---|
| procedure | `Court_debate` | `covered` / `missing` |
| law | `中华人民共和国刑法第一百三十三条之一` | `verified` / `unverified` |
| fact | `赔偿`, `谅解`, `自首` | `grounded` / `introduced` |
| number | `4000元`, `2个月`, `197毫克` | `grounded` / `introduced` |

这部分是核心创新。它使庭审模拟不再只是生成文本，而是生成可审计、可约束、可用于训练奖励的法律过程。

### 2.4 法律引用规范化与核验

模型可能用多种形式引用同一法条，例如：

- `《刑法》第133条之一`
- `刑法第133条之一`
- `中华人民共和国刑法第一百三十三条之一`

TraceCourt 会将简称补全为法律全称，将阿拉伯数字条号转为中文数字条号，并处理司法解释中的括号变体。随后，系统在 `resource/law.json` 中核验法条是否存在。无法核验的引用会被标记为 `legal_citation` 风险。

### 2.5 事实与数字 Grounding

TraceCourt 重点监测对定罪量刑影响较大的事实：

- 赔偿；
- 谅解；
- 自首；
- 坦白；
- 前科；
- 无证；
- 酒精含量；
- 认罪认罚；
- 行政处罚；
- 罚款。

如果这些事实在当前发言中出现，但在案件材料和此前庭审记录中没有依据，则被标记为 introduced。系统还会追踪刑期、罚金、损失金额、酒精含量等数字事实，因为这些内容直接影响法律判决预测。

### 2.6 诱导性讯问检测

在法庭调查阶段，系统检测公诉人和辩护人的发问是否存在诱导性。例如：

- “你是否已经……”
- “你承认……对吗”
- “事实是不是……”

如果问题将待证明事实直接嵌入问题中，并要求被告人确认，系统会提示应改写为开放式或分解式问题。这有助于提升公诉人 lawful questioning 质量。

### 2.7 Verified Judgment Brief

宣判前，TraceCourt 构造 verified judgment brief，内容包括：

1. 从案件材料中抽取的已核验事实锚点；
2. 庭审记录中出现且可由本地法条库核验的法律依据；
3. 未核验法律、无依据事实等风险项；
4. 宣判约束，例如不得采信未质证证据，不得将未核验赔偿、谅解、自首作为既定事实。

该 brief 会被注入审判长最终裁判提示词中。与原 SimCourt 相比，这一步有望提升判决预测性能，因为审判长不再完全依赖长上下文中的混杂发言，而是获得一个更干净、更可验证的裁判输入。

## 3. 实验

### 3.1 实现

TraceCourt 在代码中实现为 ProcGuard：

- 核心文件：`simcourt_guard.py`；
- 运行时接入：`main.py`、`multirun.py`；
- 离线实验：`experiments/procguard_experiment.py`。

运行模式：

```bash
python main.py --guard_mode off
python main.py --guard_mode advisory
python main.py --guard_mode revise
```

离线审计：

```bash
python experiments/procguard_experiment.py
```

### 3.2 离线审计设置

我们使用 50 份 SimCourt 过程评价庭审记录，路径为 `experiments/process_evaluation/Trials/SimCourt`。对应案件材料来自 `data/data_process_evaluation`，法条库为 `resource/law.json`。

### 3.3 离线审计结果

| 指标 | 数值 |
|---|---:|
| 审计庭审记录数 | 50 |
| 平均 ProcGuard score | 46.48 |
| 事实根据风险 | 603 |
| 法律引用风险 | 509 |
| 诱导性讯问风险 | 9 |
| 可核验法条 trace | 1367 |
| 不可核验法条 trace | 509 |
| 已 grounded 事实 trace | 1193 |
| 新引入关键事实 trace | 114 |
| 已 grounded 数字 trace | 6590 |
| 新引入数字 trace | 565 |

结果说明，当前 SimCourt 记录通常能保持五阶段流程完整，但在法律引用和事实根据上仍存在明显风险。这与原论文中关于合法性控制、讯问合规和法条推理稳定性的局限高度一致。

### 3.4 预期在线实验与性能改进

完整投稿应比较以下系统：

1. SimCourt；
2. SimCourt + advisory TraceCourt；
3. SimCourt + revise TraceCourt；
4. SimCourt + verified brief only；
5. full TraceCourt。

评价指标包括：

- LJP：刑期相对误差、刑期 hit rate、缓刑准确率、罚金准确率；
- 过程质量：原 SimCourt 的 30 项专家偏好评价；
- 可验证性：法律引用准确率、无依据事实率、诱导性讯问率；
- 成本：token、延迟、重写比例。

预期改进机制如下：

- advisory/revise 减少局部发言风险，提高专家过程评价偏好；
- verified judgment brief 在宣判前过滤噪声和无依据事实，提高判决预测；
- trace graph 提供更细粒度训练信号，可进一步用于 SFT/RL 训练 courtroom agents。

## 4. 结论

本文提出 TraceCourt，一个基于程序、证据和法条 trace 的 proof-carrying 多智能体法庭模拟框架。它将 SimCourt 从提示词驱动的庭审角色扮演，升级为可验证、可约束、可审计的法律过程生成。当前实现轻量、可插拔、默认不改变原系统行为，并已能对已有 50 份庭审记录进行离线审计。初步结果显示，法庭模拟的核心挑战已经从“能否生成完整庭审”转向“生成内容是否具有法律可验证性”。TraceCourt 为 CCF-A 级投稿提供了一个更具创新性的方向：面向高风险多智能体生成的 proof-carrying controllable generation。
