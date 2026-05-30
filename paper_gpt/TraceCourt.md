# TraceCourt 技术文档

> 项目路径：`/home/featurize/work/SimCourt`  
> 技术主题：面向可验证推理的多智能体刑事法庭模拟框架  
> 当前实现名：`ProcGuard`，位于 `simcourt_guard.py`  
> 论文命名建议：TraceCourt

![TraceCourt Architecture](assets/tracecourt_architecture.png)

图 1 使用 GPT 原生文生图模型生成，展示 TraceCourt 在 SimCourt 上增加的“程序/证据/法条留痕与合法性校验”层。

## 1. 总体结论

SimCourt 的现有代码已经形成了清晰的多智能体法庭模拟框架：`main.py` 负责五阶段庭审流程编排，`agent.py` 负责审判长、公诉人、辩护人、被告人等角色智能体的策略和发言生成，`frontEnd.py` 提供 Gradio 演示界面，`LLM/` 和 `api_pool/` 封装模型调用，`data/`、`experiments/` 和 `settings/` 提供案例、配置和实验记录。

从代码逻辑看，原始 SimCourt 的核心优势在于：

- 通过五阶段程序约束生成庭审，而不是直接让模型预测判决；
- 将审判长、公诉人、辩护人、被告人建模为不同角色智能体；
- 在庭审过程中持续保存结构化庭审记录；
- 能同时服务过程评价和法律判决预测任务。

当前代码中新加入的 `simcourt_guard.py` 使项目有一个更值得投稿和扩展的方向：TraceCourt。它不再只强调“生成像庭审的文本”，而是把庭审生成升级为“带程序、证据、法条 trace 的可验证法律过程生成”。这一 idea 具备较强新颖性和有效性潜力，适合作为论文主线继续完善。

需要注意的是，当前 TraceCourt 已完成原型与离线审计，但还没有完成完整在线对照实验。因此，文档中的性能提升应表述为“预期机制”和“待验证假设”，不能直接声称已有在线性能提升。

## 2. 运行环境

用户指定运行项目时需要先激活环境：

```bash
source activate /home/featurize/work/court_env
cd /home/featurize/work/SimCourt
```

安装依赖：

```bash
pip install -r requirements.txt
```

启动 UI：

```bash
python main.py
```

启用 TraceCourt advisory 模式：

```bash
python main.py --guard_mode advisory
```

启用 TraceCourt revise 模式：

```bash
python main.py --guard_mode revise
```

离线审计已有庭审记录：

```bash
python experiments/procguard_experiment.py --write_briefs
```

## 3. 代码框架审查

### 3.1 顶层文件

| 文件/目录 | 职责 | 技术备注 |
|---|---|---|
| `main.py` | 五阶段庭审主流程、角色创建、历史记录、最终判决与存档 | 当前最核心的控制器 |
| `agent.py` | 简化版角色智能体，包含基础 Agent、诉讼参与人 Agent、审判长 Agent | demo 版本关闭了部分高成本反思/检索 |
| `agent_full.py` | 完整版角色智能体 | 保留更重的 memory、strategy、reflection 机制 |
| `frontEnd.py` | Gradio UI、角色发言展示、文本记录保存 | UI 与后端状态耦合较强 |
| `simcourt_guard.py` | TraceCourt/ProcGuard 守卫层 | 新增模块，负责程序、事实、法条、数字和诱导性问题检查 |
| `multirun.py` | 命令行批量模拟入口 | 适合批实验，当前需手动改 `simu_list` |
| `LLM/` | 模型抽象与客户端 | `APILLM` 统一调用 OpenAI/Wenxin/Zhipu/Proxy |
| `api_pool/` | 多模型 API 路由和本地模型服务 | 存在硬编码 key/URL 风险，正式发布前应清理 |
| `settings/` | 角色配置、阶段 prompt、评价任务 | prompt 配置化程度较好 |
| `data/` | 判决预测、过程评价、数据生成脚本与数据 | 覆盖 LJP 和 process evaluation |
| `experiments/` | 基线、消融、过程评价、人类/LLM 标注、TraceCourt 离线审计 | 适合作为论文实验基础 |
| `paper_gpt/` | 本次生成的技术文档和论文草稿 | 新增 |

### 3.2 主调用链

```mermaid
flowchart TD
    A["main.py / multirun.py"] --> B["CourtSimulation"]
    B --> C["load settings/*.json"]
    B --> D["load case data"]
    B --> E["create role agents"]
    E --> E1["Agent_Judge"]
    E --> E2["Agent_litigants: prosecutor"]
    E --> E3["Agent_litigants: defense counsel"]
    E --> E4["Agent_litigants: defendant"]
    B --> F["Preparation"]
    F --> G["Court_investigation"]
    G --> H["Presentation_of_evidence"]
    H --> I["Court_debate"]
    I --> J["Defendant_statement + Judgment"]
    J --> K["save JSON/TXT transcript"]
    B -. optional .-> L["SimCourtGuard / TraceCourt"]
    L --> M["advisory hint"]
    L --> N["candidate audit"]
    L --> O["verified judgment brief"]
```

### 3.3 `main.py` 逻辑

`CourtSimulation` 是整个系统的控制中枢，继承自 `frontEnd`。关键步骤如下：

1. 初始化配置：读取角色配置 `settings/example_role_config.json` 和阶段 prompt `settings/stage_prompt.json`。
2. 创建角色：`create_agent()` 根据角色配置创建审判长或诉讼参与人。
3. 执行庭审：`run_simulation()` 按固定顺序调用五个阶段函数。
4. 生成发言：每个阶段中调用 `get_response()`，再由 `Agent.execute()` 调用 LLM。
5. 记录历史：`add_to_history()` 将发言写入 `global_history`，阶段结束后合并到 `full_history`。
6. 最终判决：`statement_stage()` 构造最终判决 prompt，并保存判决书和庭审记录。
7. TraceCourt：当 `guard_mode != "off"` 时，`get_response()` 注入守卫提示或触发重写，最终判决前注入 `verified_brief`。

### 3.4 五阶段庭审流程

| 阶段 | 方法 | 主要功能 |
|---|---|---|
| 庭审准备 | `preparation_stage()` | 书记员纪律、审判长入庭、查明身份、权利告知、回避询问 |
| 法庭调查 | `investigation_stage()` | 宣读起诉书、认罪认罚询问、公诉人/辩护人/审判长讯问 |
| 举证质证 | `Presentation_of_evidence()` | 公诉方证据、辩方证据、三性质证、审判长组织回应 |
| 法庭辩论 | `debate_stage()` | 公诉意见、被告自行辩护、辩护意见、补充辩论和新焦点辩论 |
| 被告陈述与宣判 | `statement_stage()` | 最后陈述、判决、判决书生成、法庭教育、闭庭 |

该流程符合中国刑事一审庭审的基本结构，是 SimCourt 最重要的工程资产。

### 3.5 `agent.py` 逻辑

`agent.py` 目前是简化版本，核心结构如下：

```mermaid
classDiagram
    class Agent {
      id
      name
      role
      instruction
      llm
      evidence_pool
      memory
      crime3aspect
      set_instruction()
      execute()
      speak()
      plan()
      reflect_and_update()
    }
    class Agent_litigants {
      strategy
      questions
      preparation()
      for_defendant()
      set_strategy()
    }
    class Agent_Judge {
      debate_focus
      preparation()
      call_thought()
    }
    Agent <|-- Agent_litigants
    Agent <|-- Agent_Judge
```

`Agent` 负责通用 LLM 调用、上下文格式化、法律检索计划和发言生成；`Agent_litigants` 用于公诉人、辩护人和被告人；`Agent_Judge` 增加辩论焦点和事实查明状态。

简化版中有大量 planning、retrieval、reflection 代码被注释或短路，这是为了降低 demo 运行时间和 API 成本。正式论文实验如果要体现完整智能体能力，建议切换到 `agent_full.py` 和 `main_full.py`，或者明确说明当前使用简化版。

### 3.6 模型调用层

`LLM/apillm.py` 将不同模型平台统一成 `generate(instruction, prompt)` 接口。调用链为：

```mermaid
sequenceDiagram
    participant Agent
    participant APILLM
    participant Client
    participant API
    Agent->>APILLM: generate(instruction, prompt)
    APILLM->>Client: send_request(messages)
    Client->>API: chat/completion request
    API-->>Client: text
    Client-->>APILLM: text
    APILLM-->>Agent: text
```

工程风险：

- `api_pool/api_pool.py` 存在硬编码 `BASE_URL` 和 `API_KEY`，正式开源或投稿附录中必须删除或改为环境变量。
- 多个 client 的参数签名不完全一致，例如 `OpenAIClient.send_request()` 未接收 `temperature`、`max_tokens`；当前默认 UI 走 proxy 时影响较小，但长期维护应统一接口。
- `api_pool` 中本地服务端口写死为 `127.0.0.1:8002/8005`，需要在 README 中说明。

## 4. TraceCourt / ProcGuard 设计

### 4.1 设计动机

原始 SimCourt 已经能生成完整庭审，但法律系统最关键的问题不是“像不像”，而是：

- 程序是否合法；
- 事实是否来自案件材料或前序庭审；
- 法条是否真实存在并能核验；
- 发问是否存在诱导性；
- 最终判决是否建立在可采事实和可核验法律之上。

TraceCourt 的核心 idea 是将庭审记录转化为一个可检查的 trace graph，使每个重要事实、数字、法条和程序节点都拥有状态标签。

### 4.2 Trace 类型

| Trace 类型 | 示例 | 状态 | 来源 |
|---|---|---|---|
| `procedure` | `Court_debate` | `covered` / `missing` | transcript |
| `law` | `中华人民共和国刑法第一百三十三条之一` | `verified` / `unverified` | `resource/law.json` 或 generated |
| `fact` | `赔偿`、`谅解`、`自首` | `grounded` / `introduced` | case/prior record 或 generated |
| `number` | `197毫克`、`2个月`、`5000元` | `grounded` / `introduced` | case/prior record 或 generated |

### 4.3 守卫层流程

```mermaid
flowchart LR
    A["role + stage + recent history"] --> B["build_prompt_hint"]
    B --> C["agent generates candidate"]
    C --> D{"guard_mode"}
    D -- off --> E["accept utterance"]
    D -- advisory --> E
    D -- revise --> F["audit_candidate"]
    F --> G{"warning/error?"}
    G -- no --> E
    G -- yes --> H["revision_hint"]
    H --> I["one-step rewrite"]
    I --> E
    E --> J["add_to_history"]
```

### 4.4 核心算法

#### 4.4.1 程序状态机

`STAGE_ORDER` 将庭审表示为单向状态序列：

1. `Preparation`
2. `Court_investigation`
3. `Presentation_of_evidence`
4. `Court_debate`
5. `Defendant_statement`

`audit_record()` 检查：

- 阶段是否覆盖；
- 阶段是否回退；
- 是否出现权利告知、回避、质证、最后陈述等必要标记。

#### 4.4.2 法条核验

`CITATION_RE` 抽取法律引用；`_citation_candidates()` 做规范化：

- `刑法` → `中华人民共和国刑法`
- `刑事诉讼法` → `中华人民共和国刑事诉讼法`
- `第133条之一` → `第一百三十三条之一`
- 处理司法解释中 `<...>` 与 `《...》` 的变体

然后在 `resource/law.json` 中核验。如果无法命中，生成 `legal_citation` finding。

#### 4.4.3 事实 grounding

`UNSUPPORTED_FACT_TERMS` 目前监测：

- 赔偿；
- 谅解；
- 自首；
- 坦白；
- 前科；
- 无证；
- 酒精；
- 认罪认罚；
- 行政处罚；
- 罚款。

如果关键事实出现在当前发言中，但没有出现在案件材料或历史记录中，则标记为 `fact_grounding` 风险。

#### 4.4.4 数字 grounding

`NUMERIC_FACT_RE` 监测：

- 金额，如 `5000元`；
- 刑期，如 `6个月`、`2年`；
- 酒精含量，如 `197毫克`；
- 比例、人数、次数等。

数字不会全部当作错误，因为判决本身可能新生成刑期和罚金。当前实现将新增数字标记为 `info`，提示其需要推理来源。

#### 4.4.5 诱导性讯问检测

`_check_leading_question()` 只在法庭调查阶段检查公诉人和辩护人。典型风险：

- “你是否已经……”
- “你承认……对吗”
- “事实是不是……”

这类问题可能把待证明事实直接塞入问题，弱化被告人的自由陈述。

### 4.5 Verified Judgment Brief

最终判决前，`statement_stage()` 调用：

```python
verified_brief = self._guard_verified_brief()
```

`SimCourtGuard.build_verified_brief()` 生成：

- 已核验案件事实锚点；
- 已核验法律依据；
- 裁判前风险提示；
- 宣判约束。

这一步是提升 LJP 结果的关键机制。它能让审判长在长庭审记录之外，额外获得一个更短、更干净、更可核验的裁判输入。

## 5. 现有离线实验结果

运行：

```bash
source activate /home/featurize/work/court_env
python experiments/procguard_experiment.py --write_briefs
```

已有结果文件：

- `experiments/procguard/procguard_report.json`
- `experiments/procguard/procguard_summary.md`

### 5.1 TraceCourt 离线审计

| 指标 | 数值 |
|---|---:|
| 审计庭审记录数 | 50 |
| 平均 ProcGuard score | 46.48 |
| 最低分 | 0.00 |
| 最高分 | 96.00 |
| fact-grounding findings | 603 |
| legal-citation findings | 509 |
| leading-question findings | 9 |
| verified law traces | 1367 |
| unverified law traces | 509 |
| grounded fact traces | 1193 |
| introduced key-fact traces | 114 |
| grounded numeric traces | 6590 |
| introduced numeric traces | 565 |

解读：

- 五阶段流程大体完整，`procedure:covered` 为 250，对应 50 份记录 × 5 个阶段；
- 法条引用风险较多，说明生成模型经常产生格式不一致或无法在本地法条库核验的引用；
- 事实 grounding 风险较多，说明模型可能把赔偿、谅解、自首、前科、罚款等关键情节当成既定事实；
- 新增数字事实很多，说明刑期、罚金、酒精含量、金额等需要更强的数值追踪和推理解释；
- 诱导性问题数量较少但仍存在，说明法庭调查阶段仍需要程序合法性控制。

### 5.2 过程评价基础

已有 LLM 评价统计显示，SimCourt 与真实庭审比较时，在 30 个评价维度、50 个样本上累计结果为：

| 对比 | SimCourt 优 | 平局 | 对方优 |
|---|---:|---:|---:|
| SimCourt vs real human trial | 1179 | 188 | 133 |
| SimCourt vs AgentCourt | 262 | 6 | 32 |
| SimCourt vs AgentsCourt | 264 | 2 | 34 |

这些结果说明 SimCourt 的过程质量本身已经有较强基础。TraceCourt 的价值不在于替代 SimCourt，而在于补齐“可验证性”和“合法性控制”。

## 6. Idea 新颖性评估

### 6.1 是否足够新颖

结论：足够作为论文主线，但需要避免表述成“又一个多智能体法庭模拟”。推荐主张是：

> TraceCourt is a proof-carrying multi-agent court simulation framework that transforms courtroom dialogue into a procedure-evidence-law trace graph.

这个主张与已有工作的差异：

| 方向 | 典型做法 | TraceCourt 差异 |
|---|---|---|
| LJP 模型 | 从事实描述直接预测法条、罪名、刑期 | 先生成庭审过程，再用可验证 brief 支撑判决 |
| RAG 法律问答 | 检索法条/案例后生成答案 | 不只是检索，而是对每轮庭审发言做 trace 和风险标记 |
| 多智能体法庭模拟 | 用角色对话提升真实感或判决质量 | 增加程序、事实、法条、数字的机器可审计证明层 |
| Hallucination detection | 通用事实一致性检测 | 针对刑事庭审设计关键事实、法条、程序与诱导性讯问检测 |
| Constitutional/guardrail prompting | 靠原则提示和自我修正 | 把候选发言映射为结构化 trace，再决定是否重写 |

### 6.2 有效性判断

TraceCourt 的有效性来自四个机制：

1. **局部发言约束**：advisory mode 在每轮生成前提醒角色当前阶段、角色边界和事实/法条约束。
2. **候选发言重写**：revise mode 对高风险发言触发一次重写。
3. **全局裁判 brief**：最终判决前将可核验事实和法条浓缩给审判长。
4. **可审计指标**：离线审计产出 legal citation accuracy、unsupported fact rate、leading question rate 等指标。

这些机制和法律任务高度相关，因此具备有效性潜力。当前离线审计已经证明原始记录存在大量可验证性风险，但还需要在线 ablation 证明 TraceCourt 能降低这些风险并改善 LJP。

### 6.3 投稿级增强建议

要把该 idea 打磨成强论文，建议补充：

- `off`、`advisory`、`revise`、`brief-only`、`full` 五组在线对照；
- 统计每组的法条核验率、事实无依据率、诱导性讯问率；
- 统计判决预测中的刑期相对误差、缓刑准确率、罚金误差；
- 报告重写比例、平均 token 开销和延迟；
- 人类法律专家盲评 TraceCourt 是否提升程序合法性和证据严谨度；
- 对 `introduced number` 做更细粒度分类，区分案件事实数字和裁判生成数字。

## 7. 代码质量与风险清单

### 7.1 已补充注释的位置

本次已在以下文件补充解释性注释：

- `agent.py`
  - 模块职责；
  - `Context`；
  - `Agent`；
  - 证据池；
  - 刑法三阶层 prompt；
  - `execute()`、`speak()`、`plan()`；
  - `Agent_litigants` 和 `Agent_Judge`。
- `main.py`
  - `CourtSimulation` 职责；
  - guard mode；
  - 角色创建；
  - 历史记录；
  - 五阶段方法；
  - TraceCourt advisory/revise/brief 接入点。
- `simcourt_guard.py`
  - case grounding；
  - single-candidate audit；
  - 单轮审计逻辑；
  - 诱导性问题检测；
  - 全局程序检测。
- `multirun.py`
  - 批运行入口和 `simu_list` / `data_source` 用法。

### 7.2 主要工程风险

| 风险 | 位置 | 影响 | 建议 |
|---|---|---|---|
| API key/BASE_URL 硬编码 | `api_pool/api_pool.py` | 开源与安全风险 | 改为 `.env` 或环境变量，不提交真实 key |
| UI 与模拟状态耦合 | `frontEnd.py` / `main.py` | 不利于测试和批运行 | 抽象 `CourtSimulationCore`，UI 只订阅事件 |
| `simple` 魔法数字 | `agent.py` / `main.py` | 可读性较差，容易误用 | 改为 Enum，例如 `TurnMode.FINAL_JUDGMENT` |
| evidence 更新短路 | `agent.py:update_evidence()` | 角色无法动态感知新证据 | 正式实验可开启或清理死代码 |
| reflection 被全局 return | `main.py:reflect_and_summary()` | 简化版缺少记忆/策略更新 | 论文实验需说明或使用 full 版 |
| 法条核验依赖字符串匹配 | `simcourt_guard.py` | 可能误报格式差异 | 增加法条 ID、别名表、模糊匹配 |
| 事实 grounding 词表较小 | `simcourt_guard.py` | 漏检更多关键情节 | 扩展为罪名/案由自适应词表 |
| 数字 grounding 粗粒度 | `simcourt_guard.py` | 判决数字和事实数字混在一起 | 按金额、刑期、酒精、损失分类 |
| 输出目录和时间戳写死 | `frontEnd.py` / `main.py` | 实验复现不方便 | 参数化 output root 和 run id |

### 7.3 逻辑缺陷与修复建议

1. `Agent.update_evidence()` 当前第一行 `return`，后续证据池合并代码不可达。  
   如果正式实验需要智能体在举证阶段后动态更新证据，应去掉 `return`。

2. `reflect_and_summary()` 当前第一行 `return`，导致策略反思、记忆总结、thought 保存逻辑不可达。  
   如果论文强调 memory/reflection，请使用 `main_full.py` 或恢复该逻辑。

3. `OpenAIClient.send_request()` 不接受 `max_tokens` 和 `temperature`。  
   当前 `APILLM.generate()` 会透传参数，某些平台可能触发签名错误。建议统一所有 client 的函数签名。

4. `frontEnd.check_run()` 永远 `return False`。  
   这会导致重复运行检查失效。批实验时应恢复匹配文件判断。

5. TraceCourt 的 `_check_unsupported_fact()` 使用词级包含判断。  
   它简单、可解释、成本低，但对否定句、同义词、复杂事实链支持不足。论文中应承认这是 lightweight deterministic verifier。

## 8. 推荐论文技术路线

### 8.1 方法命名

推荐：

- 论文名：TraceCourt
- 模块名：ProcGuard
- 图中层名：Procedure-Evidence-Law Trace Layer
- 核心中间表示：Evidence-Law Trace Graph
- 最终判决输入：Verified Judgment Brief

### 8.2 实验设计

| 实验组 | 描述 |
|---|---|
| SimCourt | 原始系统 |
| TraceCourt-Advisory | 只加入 stage/role-aware guard prompt |
| TraceCourt-Revise | advisory + 候选发言 deterministic audit + 一次重写 |
| TraceCourt-Brief | 只在宣判前加入 verified judgment brief |
| TraceCourt-Full | advisory + revise + verified brief |

### 8.3 指标

过程合法性：

- stage coverage；
- required marker coverage；
- leading-question rate；
- legal citation verification rate；
- unsupported fact rate；
- introduced numeric rate。

判决预测：

- imprisonment relative error；
- imprisonment hit rate；
- probation accuracy；
- fine relative error；
- fine hit rate。

成本：

- average turns；
- token cost；
- wall-clock latency；
- revision ratio。

### 8.4 预期结果

合理假设：

- `advisory` 会降低事实幻觉和诱导性问题；
- `revise` 会进一步降低 warning/error，但增加 token 成本；
- `brief-only` 对最终 LJP 指标影响最大，因为它直接改变审判长宣判输入；
- `full` 在过程质量和判决预测上综合最好。

## 9. 文件产物

本次输出：

- `paper_gpt/TraceCourt.md`：详细技术文档；
- `paper_gpt/TraceCourt_IEEE.md`：英文 IEEE 风格论文草稿；
- `paper_gpt/TraceCourt_IEEE_zh.md`：中文论文草稿；
- `paper_gpt/assets/tracecourt_architecture.png`：GPT 原生文生图生成的架构图。

## 10. 参考资料

[1] Chaojun Xiao et al., “CAIL2018: A Large-Scale Legal Dataset for Judgment Prediction,” arXiv:1807.02478, 2018. https://arxiv.org/abs/1807.02478  
[2] Haoxi Zhong et al., “Legal Judgment Prediction via Topological Learning,” EMNLP 2018. https://aclanthology.org/D18-1390/  
[3] Wenmian Yang et al., “Legal Judgment Prediction via Multi-Perspective Bi-Feedback Network,” IJCAI 2019. https://www.ijcai.org/proceedings/2019/567  
[4] Patrick Lewis et al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,” NeurIPS 2020. https://arxiv.org/abs/2005.11401  
[5] Timo Schick et al., “Toolformer: Language Models Can Teach Themselves to Use Tools,” NeurIPS 2023. https://arxiv.org/abs/2302.04761  
[6] Potsawee Manakul et al., “SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models,” EMNLP 2023. https://arxiv.org/abs/2303.08896  
[7] Yue Shen et al., “ChatLaw: Open-Source Legal Large Language Model with Integrated External Knowledge Bases,” arXiv:2306.16092, 2023. https://arxiv.org/abs/2306.16092  
[8] “AgentCourt: Simulating Court with Adversarial Evolvable Lawyer Agents,” arXiv:2408.08089, 2024. https://arxiv.org/abs/2408.08089  
[9] “AgentsCourt: Building Judicial Decision-Making Agents with Court Debate Simulation and Legal Knowledge Augmentation,” arXiv:2403.02959, 2024. https://arxiv.org/abs/2403.02959  
[10] “Large Legal Fictions: Profiling Legal Hallucinations in Large Language Models,” arXiv:2401.01301, 2024. https://arxiv.org/abs/2401.01301
