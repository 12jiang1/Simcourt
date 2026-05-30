# TraceCourt：基于程序、证据与法条 Trace 的 Proof-Carrying 多智能体法庭模拟

## 摘要

基于大语言模型的多智能体系统能够自动模拟法庭互动，并服务法律教育、法律训练和法律判决预测。然而，现有法庭模拟系统主要强调角色扮演流畅性和庭审流程完整性，对事实依据、法律引用有效性和程序合法性的显式控制仍然不足。在法律场景中，这一缺陷具有高风险：生成的庭审记录可能看似真实，却引入未被证据支持的赔偿、谅解、自首等情节，引用无法核验的法条，或在法庭调查阶段提出诱导性问题。本文提出 TraceCourt，一个构建在 SimCourt 之上的 proof-carrying 多智能体法庭模拟框架。TraceCourt 将庭审对话转化为程序-证据-法条 trace graph，并实现了一个轻量确定性守卫模块 ProcGuard，用于检查阶段覆盖、法律引用、关键事实依据、数字事实和诱导性讯问。系统支持 off、advisory 和 revise 三种运行模式。最终宣判前，TraceCourt 构造 verified judgment brief，为审判长智能体提供可核验事实锚点、可核验法律依据和未解决风险提示。我们在 50 份已有 SimCourt 庭审记录上进行离线审计，发现 1367 条可核验法条 trace、509 条不可核验法条 trace、1193 条已 grounded 事实 trace、114 条新引入关键事实 trace、6590 条已 grounded 数字 trace 和 565 条新引入数字 trace。结果表明，现有法庭模拟具有较强流程基础，但法律可验证性仍是核心瓶颈。TraceCourt 为高风险法律多智能体系统提供了一条可审计、可控制、带证明留痕的生成路径。

**关键词**：法律人工智能；多智能体系统；法庭模拟；法律判决预测；幻觉检测；检索增强生成；proof-carrying generation。

## I. 引言

模拟法庭是法律教育、职业训练和庭审推理训练的重要方式。传统模拟法庭依赖法官、检察官、律师、教师和学生的协作，成本高且难以规模化。大语言模型智能体为自动生成庭审过程提供了新的技术路线。SimCourt 正是这一方向的代表系统之一，它将中国刑事庭审建模为五阶段流程，并为审判长、公诉人、辩护人、被告人和书记员设置不同角色智能体。

但是，法庭模拟不能只追求“像庭审”。一份庭审记录是否可用，取决于它是否遵循程序、是否基于证据、是否正确引用法律。生成式模型可能保持表面流程，却产生严重法律风险。例如，公诉人可能提出诱导性问题，辩护人可能引入材料中不存在的赔偿或谅解情节，审判长可能引用本地法条库无法核验的法律依据。此类问题会直接影响程序合法性、法律训练价值和下游法律判决预测结果。

本文认为，法庭模拟的下一步应当是 proof-carrying generation。换言之，每一个关键法律事实都应能追溯到案件材料或前序庭审记录，每一个法律引用都应能在法条库中核验，每一个程序节点都应能被机器检查。因此，庭审记录不应只被看作自然语言文本，而应被转化为可机器审计的 trace graph。

本文提出 TraceCourt。TraceCourt 保留 SimCourt 原有角色和五阶段庭审流程，在生成环节外部增加神经-符号守卫层。角色发言前，系统注入与阶段和角色相关的合法性提示；发言生成后，系统可对候选发言进行确定性审计，并在发现高风险项时要求重写一次；最终判决前，系统构造 verified judgment brief，将长庭审记录中的可靠事实、可核验法条和风险项整理为裁判输入。

本文贡献如下：

1. 将多智能体法庭模拟形式化为程序-证据-法条 trace graph 上的 proof-carrying constrained generation；
2. 实现轻量级 ProcGuard 模块，覆盖阶段顺序、法律引用、事实依据、数字事实和诱导性讯问检测；
3. 将 TraceCourt 接入 SimCourt，支持 off、advisory、revise 三种模式，并保持向后兼容；
4. 在 50 份已有 SimCourt 庭审记录上进行离线审计，揭示当前系统中可验证性风险的主要来源。

## II. 相关工作

### A. 法律判决预测

法律判决预测旨在根据案件事实预测法律结果，包括适用法条、罪名、刑期、缓刑和罚金等。CAIL2018 发布了大规模中文刑事案件数据集，使中文法律判决预测成为标准研究任务 [1]。后续工作通过拓扑学习建模法条、罪名和刑期之间的依赖关系 [2]，或通过多视角反馈网络提升多任务预测效果 [3]。这些方法通常从事实描述直接预测结果，而不模拟法庭中的举证、质证和辩论过程。

### B. 法律大模型与知识增强

法律大模型和法律助手通常通过领域预训练、指令微调、检索增强或外部知识库来降低法律幻觉并提升问答质量。代表性系统包括 ChatLaw、LawGPT、Lawyer LLaMA 等。检索增强生成 [4] 和 Toolformer 等工具调用方法 [5] 说明外部知识可以改善模型能力。TraceCourt 与普通检索增强不同：它不只是把法条检索结果提供给模型，而是检查模型生成的法律引用是否真的能被法条库核验。

### C. 幻觉检测与受控生成

SelfCheckGPT 等方法通过模型自一致性或外部证据估计事实可靠性 [6]。Constitutional AI 和相关 guardrail 方法则通过原则、批评和重写提升生成安全性。TraceCourt 将这一思想专门化到法律庭审场景：它不是给出通用幻觉标签，而是围绕程序、证据、法律、事实、数字和发问方式构造法律语义 trace。

### D. 多智能体法律模拟

AgentCourt 使用对抗进化律师智能体模拟庭审互动 [8]；AgentsCourt 引入法庭辩论模拟和法律知识增强，用于司法决策 [9]。这些工作说明多智能体协作和对抗可以提高法律推理质量。TraceCourt 与它们互补：它不只是增强角色互动，而是为庭审生成增加可审计证明层。

## III. 方法细节

### A. 总体框架

TraceCourt 包裹在 SimCourt 生成循环外部。SimCourt 原本已经包含五个核心阶段：庭审准备、法庭调查、举证质证、法庭辩论、最后陈述与宣判。TraceCourt 在三个位置发挥作用：

1. **Advisory prompt**：生成前注入与角色和阶段相关的合法性约束；
2. **Candidate audit and revision**：生成后审计候选发言，在 revise 模式下触发一次重写；
3. **Verified judgment brief**：最终判决前构造带证明留痕的裁判简报。

![TraceCourt Architecture](assets/tracecourt_architecture.png)

### B. 程序 Trace

TraceCourt 将中国刑事庭审表示为五个有序状态：

1. `Preparation`；
2. `Court_investigation`；
3. `Presentation_of_evidence`；
4. `Court_debate`；
5. `Defendant_statement`。

验证器检查阶段覆盖和阶段顺序是否单调。同时，它检查最低限度程序标记，例如权利告知、回避询问、质证和最后陈述。缺失程序标记会形成 procedure finding。

### C. Evidence-Law Trace Graph

TraceCourt 将庭审记录映射为 trace items：

| Trace 类型 | 示例 | 状态 |
|---|---|---|
| procedure | `Court_debate` | `covered` / `missing` |
| law | `中华人民共和国刑法第一百三十三条之一` | `verified` / `unverified` |
| fact | `赔偿`、`谅解`、`自首` | `grounded` / `introduced` |
| number | `197毫克`、`2个月`、`5000元` | `grounded` / `introduced` |

该 trace graph 是 TraceCourt 的核心中间表示。它可用于运行时重写、离线审计、奖励建模和细粒度误差分析。

### D. 法律引用核验

模型可能以不同表面形式引用同一法条，例如 `刑法第133条之一`、`《刑法》第一百三十三条之一` 或 `中华人民共和国刑法第一百三十三条之一`。TraceCourt 对简称、阿拉伯数字条号和司法解释括号变体进行规范化，然后在 `resource/law.json` 中核验。只有至少一个规范化候选项命中本地法条库时，该引用才被标记为 verified。

### E. 事实与数字 Grounding

TraceCourt 监测对定罪量刑影响较大的事实，包括赔偿、谅解、自首、坦白、前科、酒精含量、认罪认罚、行政处罚和罚款等。若这些事实出现在当前发言中，但未出现在案件材料或前序庭审记录中，则被标记为 introduced。

数字事实单独追踪，因为刑期、缓刑期限、罚金、酒精含量和损失金额会直接影响判决。当前实现对数字采取保守策略：新生成数字被标记为信息性风险，而不是自动判错，因为最终判决必然会生成新的刑期和罚金数字。

### F. 诱导性讯问检测

法庭调查阶段，公诉人和辩护人的问题应避免把待证明事实直接嵌入问题并要求被告人确认。TraceCourt 使用确定性模式检测中文庭审中的“你是否已经……”“你承认……对吗”“事实是不是……”等表达。若发现风险，系统建议改写为开放式或分解式事实询问。

### G. Verified Judgment Brief

最终判决前，TraceCourt 生成 verified judgment brief，包括：

1. 从案件材料中抽取的 grounded factual anchors；
2. 庭审记录中出现且能由本地法条库核验的法律依据；
3. 未解决 warning/error findings；
4. 裁判约束，例如不得把无依据赔偿、谅解、自首或不可核验法条作为定案事实。

该 brief 有望提升法律判决预测，因为它为审判长提供了比原始长上下文更干净的裁判输入。

### H. 实现

TraceCourt 在代码中实现为 `simcourt_guard.py`，并接入 `main.py` 和 `multirun.py`。运行方式：

```bash
source activate /home/featurize/work/court_env
python main.py --guard_mode off
python main.py --guard_mode advisory
python main.py --guard_mode revise
```

离线审计：

```bash
python experiments/procguard_experiment.py --write_briefs
```

## IV. 实验

### A. 实验设置

我们对 `experiments/process_evaluation/Trials/SimCourt` 中 50 份已有 SimCourt 过程评价庭审记录进行离线审计。对应匿名案件材料来自 `data/data_process_evaluation`，法律引用核验使用 `resource/law.json`。

该实验不直接证明在线性能提升，而是识别 TraceCourt 需要控制的具体错误通道。

### B. 离线审计结果

| 指标 | 数值 |
|---|---:|
| 审计庭审记录数 | 50 |
| 平均 ProcGuard score | 46.48 |
| 最低分 | 0.00 |
| 最高分 | 96.00 |
| fact-grounding findings | 603 |
| legal-citation findings | 509 |
| leading-question findings | 9 |
| verified law traces | 1,367 |
| unverified law traces | 509 |
| grounded fact traces | 1,193 |
| introduced key-fact traces | 114 |
| grounded numeric traces | 6,590 |
| introduced numeric traces | 565 |

结果说明，已有 SimCourt 记录通常能保持五阶段流程完整，但法律可验证性仍然是瓶颈。法律引用风险和关键事实无依据风险出现频率较高，证明 proof-carrying 守卫层是必要的。

### C. 已有过程评价背景

代码库中还包含 LLM pairwise 评价统计。对可用维度和样本进行汇总，SimCourt 在过程质量维度上相对真实庭审、AgentCourt 和 AgentsCourt 均有较多偏好：

| 对比 | SimCourt 优 | 平局 | 对方优 |
|---|---:|---:|---:|
| SimCourt vs. real human trial | 1,179 | 188 | 133 |
| SimCourt vs. AgentCourt | 262 | 6 | 32 |
| SimCourt vs. AgentsCourt | 264 | 2 | 34 |

这说明 SimCourt 已有较好的庭审过程生成基础。TraceCourt 的主要目标是补齐可验证法律依据和事实 grounding。

### D. 推荐在线实验

完整实验应比较五组系统：

1. SimCourt baseline；
2. TraceCourt-Advisory；
3. TraceCourt-Revise；
4. TraceCourt-Brief only；
5. TraceCourt-Full。

推荐指标包括刑期相对误差、刑期 hit rate、缓刑准确率、罚金误差、法律引用核验率、无依据事实率、诱导性讯问率、法律专家过程偏好、token 成本、延迟和重写比例。

## V. 结论

本文提出 TraceCourt，一个基于程序、证据和法条 trace 的 proof-carrying 多智能体法庭模拟框架。TraceCourt 将 SimCourt 从提示词驱动的角色扮演升级为可验证、可约束、可审计的法律过程生成。当前实现的 ProcGuard 模块轻量、向后兼容，并可直接用于运行时 advisory、一次重写、verified judgment brief 和离线审计。初步审计结果显示，现有庭审记录仍存在大量法律引用和事实依据风险，说明后续在线实验具有明确价值。更广泛地说，TraceCourt 提示了高风险多智能体生成系统的一条通用原则：生成对话应携带机器可检查的证明留痕。

## 参考文献

[1] C. Xiao et al., “CAIL2018: A Large-Scale Legal Dataset for Judgment Prediction,” arXiv:1807.02478, 2018. https://arxiv.org/abs/1807.02478  
[2] H. Zhong et al., “Legal Judgment Prediction via Topological Learning,” EMNLP, 2018. https://aclanthology.org/D18-1390/  
[3] W. Yang, W. Jia, X. Zhou, and Y. Luo, “Legal Judgment Prediction via Multi-Perspective Bi-Feedback Network,” IJCAI, 2019. https://www.ijcai.org/proceedings/2019/567  
[4] P. Lewis et al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,” NeurIPS, 2020. https://arxiv.org/abs/2005.11401  
[5] T. Schick et al., “Toolformer: Language Models Can Teach Themselves to Use Tools,” NeurIPS, 2023. https://arxiv.org/abs/2302.04761  
[6] P. Manakul, A. Liusie, and M. J. F. Gales, “SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models,” EMNLP, 2023. https://arxiv.org/abs/2303.08896  
[7] Y. Cui et al., “ChatLaw: Open-Source Legal Large Language Model with Integrated External Knowledge Bases,” arXiv:2306.16092, 2023. https://arxiv.org/abs/2306.16092  
[8] “AgentCourt: Simulating Court with Adversarial Evolvable Lawyer Agents,” arXiv:2408.08089, 2024. https://arxiv.org/abs/2408.08089  
[9] “AgentsCourt: Building Judicial Decision-Making Agents with Court Debate Simulation and Legal Knowledge Augmentation,” arXiv:2403.02959, 2024. https://arxiv.org/abs/2403.02959  
[10] M. Dahl et al., “Large Legal Fictions: Profiling Legal Hallucinations in Large Language Models,” arXiv:2401.01301, 2024. https://arxiv.org/abs/2401.01301
