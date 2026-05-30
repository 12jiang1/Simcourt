# Innovation Brief: TraceCourt

## Core Contribution

TraceCourt extends SimCourt with a deterministic proof-carrying guard layer that records procedure, evidence, law-citation, numeric, and questioning traces so that each simulated criminal trial turn and final judgment can be audited for procedural order, legal authority, and case-material grounding.

## Technical Novelty

- **Proof-carrying courtroom transcript.** Each turn is normalized into role, stage, content, and sequence metadata, then converted into trace items that distinguish verified, grounded, introduced, and unverified claims.
- **Procedure-aware finite-state guard.** The verifier encodes the five SimCourt trial stages and checks whether turns violate the expected courtroom order.
- **Legal-citation verification against a local law repository.** Chinese statutory citations are normalized and matched against `resource/law.json` instead of being accepted as free-form LLM text.
- **Case-material grounding for facts and numbers.** The guard flags unsupported material facts and numeric claims by comparing generated content with the indictment, evidence, defendant profile, and prior transcript context.
- **Online integration modes.** The SimCourt runtime supports `off`, `advisory`, and `revise` modes, where guard feedback can be appended to prompts or used for one bounded revision pass.

## Code Evidence

| Claim | Evidence |
| --- | --- |
| SimCourt has a fixed five-stage criminal trial state machine and records stage-aware turns. | [main.py:36](/home/featurize/work/SimCourt/main.py:36)-66 defines `CourtSimulation`, `guard_mode`, and state. [main.py:153](/home/featurize/work/SimCourt/main.py:153)-156 stores role, content, and `stage` in history. [main.py:1105](/home/featurize/work/SimCourt/main.py:1105)-1175 initializes the guard and executes Trial Preparation, Trial Investigation, Evidence Presentation, Trial Debate, and Final Statement/Judgment. |
| TraceCourt encodes the stage order and trace object schema. | [simcourt_guard.py:23](/home/featurize/work/SimCourt/simcourt_guard.py:23)-30 defines `STAGE_ORDER`. [simcourt_guard.py:98](/home/featurize/work/SimCourt/simcourt_guard.py:98)-139 defines `GuardFinding`, `TraceItem`, and `GuardReport`. |
| TraceCourt normalizes transcripts for offline audit and runtime checking. | [simcourt_guard.py:183](/home/featurize/work/SimCourt/simcourt_guard.py:183)-211 loads JSON or text transcripts and normalizes role and stage names. |
| TraceCourt provides role/stage-aware prompt hints and bounded revision. | [simcourt_guard.py:261](/home/featurize/work/SimCourt/simcourt_guard.py:261)-301 builds guard hints. [simcourt_guard.py:303](/home/featurize/work/SimCourt/simcourt_guard.py:303)-322 audits candidate turns and produces revision hints. [main.py:188](/home/featurize/work/SimCourt/main.py:188)-234 appends advisory hints and performs one revision pass in `revise` mode. |
| TraceCourt verifies legal citations using the law repository. | [simcourt_guard.py:454](/home/featurize/work/SimCourt/simcourt_guard.py:454)-525 normalizes and verifies citations. [simcourt_guard.py:241](/home/featurize/work/SimCourt/simcourt_guard.py:241)-255 loads `resource/law.json` and flattened case materials. |
| TraceCourt detects unsupported facts, numeric assertions, and leading questions. | [simcourt_guard.py:527](/home/featurize/work/SimCourt/simcourt_guard.py:527)-548 detects leading questions. [simcourt_guard.py:550](/home/featurize/work/SimCourt/simcourt_guard.py:550)-595 checks unsupported fact and numeric mentions. [simcourt_guard.py:597](/home/featurize/work/SimCourt/simcourt_guard.py:597)-639 builds corresponding trace items. |
| TraceCourt constructs a verified judgment brief before the final judgment prompt. | [simcourt_guard.py:409](/home/featurize/work/SimCourt/simcourt_guard.py:409)-452 builds a brief with grounded facts, verified authorities, risks, and sentencing constraints. [main.py:887](/home/featurize/work/SimCourt/main.py:887)-896 injects the verified brief before judgment generation. |
| The offline audit is implemented as a reproducible experiment over stored transcripts. | [experiments/procguard_experiment.py:41](/home/featurize/work/SimCourt/experiments/procguard_experiment.py:41)-75 writes summary counts, scores, and trace statistics. [experiments/procguard_experiment.py:78](/home/featurize/work/SimCourt/experiments/procguard_experiment.py:78)-107 audits transcript files and optionally writes verified briefs. |
| The baseline SimCourt agents include profile, memory, planning, retrieval, reflection, and role-specific preparation; the simplified runtime disables selected expensive planning paths. | [agent.py:50](/home/featurize/work/SimCourt/agent.py:50)-119 defines the base agent, evidence pool, memory, and liability checklist. [agent.py:177](/home/featurize/work/SimCourt/agent.py:177)-270 implements reflection updates. [agent.py:326](/home/featurize/work/SimCourt/agent.py:326)-430 implements legal retrieval and planning hooks. [agent_full.py:510](/home/featurize/work/SimCourt/agent_full.py:510)-650 contains the full litigant strategy and question-generation flow. [agent_full.py:735](/home/featurize/work/SimCourt/agent_full.py:735)-784 contains full judge preparation. |

## Potential Weaknesses or Ablation Gaps

- **No online TraceCourt accuracy result yet.** The code supports advisory and revise modes, but the repository does not contain a completed LJP or expert-process evaluation comparing `off`, `advisory`, and `revise`.
- **Heuristic grounding can over-flag paraphrases.** The current unsupported-fact detector is deterministic and pattern based; it does not yet use entailment or semantic retrieval, so legally valid paraphrases may be reported as introduced facts.
- **Citation verification is repository-bound.** A citation is only verified if it appears in the local law store after normalization; amendment history, jurisdiction hierarchy, and case-law precedential strength are not modeled.
- **Leading-question detection is shallow.** The detector catches common Chinese leading-question patterns but does not model pragmatic coercion, compound questions, or context-sensitive admissibility.
- **No efficiency table for guarded generation.** Offline audit counts are available, but latency, token overhead, and revision-rate costs for online TraceCourt simulation remain to be measured.
