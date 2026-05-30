# TraceCourt: Proof-Carrying Multi-Agent Court Simulation with Procedure, Evidence, and Law Traces

## Abstract

Large language model (LLM) agents can simulate courtroom interactions and support legal education, legal training, and legal judgment prediction. However, existing court-simulation systems mainly optimize fluent role-playing and procedural completeness, while factual grounding, legal citation validity, and procedural legality remain weakly controlled. This is risky in legal settings: a generated transcript may appear realistic while introducing unsupported mitigation facts, unverifiable statutes, or procedurally improper questions. We propose TraceCourt, a proof-carrying multi-agent court simulation framework built on top of SimCourt. TraceCourt converts courtroom dialogue into a procedure-evidence-law trace graph and introduces a deterministic guard layer, implemented as ProcGuard, that checks stage coverage, legal citations, high-impact fact grounding, numeric claims, and leading questions. It supports three runtime modes: off, advisory, and revise. Before final sentencing, TraceCourt builds a verified judgment brief that gives the judge agent a compact set of grounded factual anchors, verified legal authorities, and unresolved risk warnings. An offline audit over 50 SimCourt transcripts finds 1,367 verified law traces, 509 unverified law traces, 1,193 grounded fact traces, 114 introduced key-fact traces, 6,590 grounded numeric traces, and 565 introduced numeric traces. These results show that current court simulations are procedurally strong but still expose substantial verifiability risks. TraceCourt provides a lightweight path toward auditable, controllable, and proof-carrying generation for high-stakes legal multi-agent systems.

**Index Terms**: legal AI, multi-agent systems, court simulation, legal judgment prediction, hallucination detection, retrieval-augmented generation, proof-carrying generation.

## I. Introduction

Mock trials are widely used in legal education, professional training, and courtroom reasoning practice. Traditional mock trials require human judges, prosecutors, lawyers, and students, which makes them costly and difficult to scale. LLM-based agents provide a new way to generate courtroom proceedings automatically. SimCourt follows this direction by modeling Chinese criminal trials as a five-stage procedure and assigning courtroom roles to multiple agents.

Despite this progress, court simulation remains insufficiently verifiable. A transcript can follow the surface order of a trial while still making legally harmful mistakes. The prosecutor may ask leading questions, the defense may introduce unsupported compensation or forgiveness facts, and the judge may cite statutes that cannot be verified in the law repository. These errors are not merely stylistic because they affect procedural legitimacy, legal education value, and downstream legal judgment prediction.

We argue that the next step for court simulation is proof-carrying generation. In a legal setting, each high-impact claim should be traceable to at least one source: the procedural state, case evidence, previous transcript context, or a valid legal authority. Therefore, a generated trial should not be evaluated only as text. It should be transformed into a machine-checkable trace graph.

This paper proposes TraceCourt. TraceCourt keeps the original SimCourt roles and five-stage trial flow, but adds a neuro-symbolic guard layer around generation. Before a role speaks, TraceCourt appends a stage- and role-aware legality hint. After a candidate utterance is generated, it can deterministically audit the utterance and request one rewrite if a high-risk issue is found. Before final judgment, it builds a verified judgment brief that filters noisy dialogue into grounded facts, verified citations, and risk warnings.

The contributions are as follows:

1. We formulate multi-agent court simulation as proof-carrying constrained generation over a procedure-evidence-law trace graph.
2. We implement ProcGuard, a lightweight deterministic verifier for stage order, legal citations, fact grounding, numeric grounding, and leading questions.
3. We integrate TraceCourt into SimCourt with off, advisory, and revise modes while preserving backward compatibility.
4. We provide an offline audit on 50 existing SimCourt transcripts, revealing concrete verifiability risks that motivate the proposed method.

## II. Related Work

### A. Legal Judgment Prediction

Legal judgment prediction (LJP) aims to infer legal outcomes from case facts, including applicable law articles, charges, imprisonment terms, probation, and fines. CAIL2018 introduced a large-scale Chinese criminal-case dataset and made LJP a standard benchmark for Chinese legal AI [1]. Subsequent work modeled dependencies among law articles, charges, and penalties through topological learning [2] and multi-perspective feedback networks [3]. These methods improve prediction from fact descriptions, but they usually do not simulate the adversarial courtroom process that produces evidence evaluation and legal debate.

### B. Legal LLMs and Knowledge Augmentation

Legal LLMs and legal assistants use domain-specific pretraining, instruction tuning, retrieval, or external knowledge bases to reduce legal hallucination and improve answer quality. Representative systems include ChatLaw [7], LawGPT, Lawyer LLaMA, and other Chinese legal LLMs. Retrieval-augmented generation (RAG) [4] and tool-use approaches such as Toolformer [5] motivate the use of external legal resources. TraceCourt differs from ordinary retrieval because it does not only retrieve statutes for generation; it checks whether generated legal claims are actually traceable to legal resources.

### C. Hallucination Detection and Guarded Generation

Hallucination detection methods such as SelfCheckGPT [6] estimate factual consistency from model behavior or external evidence. Constitutional AI and related guarded-generation approaches use principles and critique/revision loops to improve safety. TraceCourt specializes this idea for legal procedure: its checks are not generic hallucination labels, but legally meaningful traces over procedure, evidence, laws, facts, numbers, and questioning style.

### D. Multi-Agent Legal Simulation

AgentCourt simulates courtroom interactions with adversarial lawyer agents [8]. AgentsCourt introduces court debate simulation and legal knowledge augmentation for judicial decision-making [9]. These systems show that multi-agent deliberation can improve legal reasoning and decision quality. TraceCourt is complementary: instead of only increasing role interaction or adversarial quality, it adds a proof layer that makes each key claim auditable.

## III. The Proposed Method Details

### A. Overview

TraceCourt wraps the SimCourt generation loop. SimCourt already contains five major trial stages: preparation, court investigation, evidence presentation and cross-examination, court debate, and final statement/judgment. TraceCourt adds three control points:

1. **Advisory prompt**: before generation, role- and stage-specific constraints are appended to the prompt.
2. **Candidate audit and revision**: after generation, the candidate utterance is checked; in revise mode, risky content triggers one rewrite.
3. **Verified judgment brief**: before final sentencing, a compact proof-carrying brief is injected into the judge prompt.

Figure 1 shows the architecture.

![TraceCourt Architecture](assets/tracecourt_architecture.png)

### B. Procedure Trace

TraceCourt formalizes Chinese criminal trial simulation as an ordered state machine:

1. `Preparation`;
2. `Court_investigation`;
3. `Presentation_of_evidence`;
4. `Court_debate`;
5. `Defendant_statement`.

The verifier checks stage coverage and monotonic order. It also checks minimal procedural markers, including rights notice, recusal inquiry, cross-examination, and final statement. Missing markers are reported as procedure findings.

### C. Evidence-Law Trace Graph

TraceCourt maps the transcript into trace items:

| Trace Kind | Example | Status |
|---|---|---|
| procedure | `Court_debate` | `covered` / `missing` |
| law | `中华人民共和国刑法第一百三十三条之一` | `verified` / `unverified` |
| fact | `compensation`, `forgiveness`, `surrender` | `grounded` / `introduced` |
| number | `197 mg`, `2 months`, `5000 RMB` | `grounded` / `introduced` |

This trace graph is the main intermediate representation. It supports runtime revision, offline audit, future reward modeling, and fine-grained error analysis.

### D. Legal Citation Verification

LLMs often cite the same law in different surface forms, such as `刑法第133条之一`, `《刑法》第一百三十三条之一`, or `中华人民共和国刑法第一百三十三条之一`. TraceCourt normalizes short law names, Arabic article numbers, and judicial-interpretation bracket variants. It then checks normalized candidates against `resource/law.json`. A citation is verified only when at least one normalized candidate is found in the local law repository.

### E. Fact and Numeric Grounding

TraceCourt monitors high-impact legal facts that commonly affect conviction and sentencing, including compensation, victim forgiveness, voluntary surrender, confession, prior record, drunk-driving alcohol concentration, confession-and-punishment acceptance, administrative penalty, and fines. A fact is grounded if it appears in the original case material or prior transcript context; otherwise it is marked as introduced.

Numeric claims are traced separately because sentencing depends on values such as imprisonment duration, probation period, fine amount, alcohol concentration, and loss amount. Current numeric grounding is conservative: newly generated numbers are flagged as informational risks rather than automatic errors because final judgments necessarily introduce sentencing numbers.

### F. Leading-Question Detection

During court investigation, prosecutors and defense counsel should avoid questions that embed the target fact and merely ask the defendant to confirm it. TraceCourt uses deterministic patterns to flag expressions such as “Do you admit...?” or “Is it true that...?” in Chinese courtroom language. The revision hint asks the agent to rewrite the question as an open or decomposed factual inquiry.

### G. Verified Judgment Brief

Before final judgment, TraceCourt builds a verified judgment brief containing:

1. grounded factual anchors extracted from case materials;
2. verified legal authorities cited in the transcript;
3. unresolved warning or error findings;
4. sentencing constraints, such as not using unsupported compensation, forgiveness, voluntary surrender, or unverified statutes as established facts.

This brief is expected to improve legal judgment prediction by giving the judge agent a cleaner decision substrate than the raw long-context transcript.

### H. Implementation

TraceCourt is implemented in `simcourt_guard.py` and integrated into `main.py` and `multirun.py`. It adds the command-line option:

```bash
python main.py --guard_mode off
python main.py --guard_mode advisory
python main.py --guard_mode revise
```

The default mode is `off`, preserving original SimCourt behavior. The offline audit script is:

```bash
python experiments/procguard_experiment.py --write_briefs
```

## IV. Experiments

### A. Setup

We run an offline audit on 50 existing SimCourt process-evaluation transcripts located in `experiments/process_evaluation/Trials/SimCourt`. Corresponding anonymized case materials are loaded from `data/data_process_evaluation`, and legal citation verification uses `resource/law.json`.

This experiment does not claim final online performance improvement. Instead, it identifies the exact error channels that TraceCourt is designed to reduce.

### B. Offline Audit Results

| Metric | Value |
|---|---:|
| Transcripts audited | 50 |
| Average ProcGuard score | 46.48 |
| Minimum score | 0.00 |
| Maximum score | 96.00 |
| Fact-grounding findings | 603 |
| Legal-citation findings | 509 |
| Leading-question findings | 9 |
| Verified law traces | 1,367 |
| Unverified law traces | 509 |
| Grounded fact traces | 1,193 |
| Introduced key-fact traces | 114 |
| Grounded numeric traces | 6,590 |
| Introduced numeric traces | 565 |

The results show that the existing SimCourt transcripts usually preserve all five stages, but legal verifiability remains a bottleneck. Legal citation risks and unsupported high-impact facts are frequent enough to justify a proof-carrying guard layer.

### C. Existing Process-Evaluation Context

The repository also contains LLM-based pairwise evaluation statistics. Aggregated over available dimensions and cases, SimCourt is preferred over real human trial transcripts in many process-quality dimensions, and also compares favorably against AgentCourt and AgentsCourt baselines:

| Comparison | SimCourt Preferred | Tie | Opponent Preferred |
|---|---:|---:|---:|
| SimCourt vs. real human trial | 1,179 | 188 | 133 |
| SimCourt vs. AgentCourt | 262 | 6 | 32 |
| SimCourt vs. AgentsCourt | 264 | 2 | 34 |

These results suggest that SimCourt has a strong procedural-generation base. TraceCourt targets the remaining weakness: verifiable legal grounding.

### D. Recommended Online Evaluation

A complete evaluation should compare five systems:

1. SimCourt baseline;
2. TraceCourt-Advisory;
3. TraceCourt-Revise;
4. TraceCourt-Brief only;
5. TraceCourt-Full.

The recommended metrics include imprisonment relative error, imprisonment hit rate, probation accuracy, fine error, legal citation verification rate, unsupported-fact rate, leading-question rate, expert process preference, token cost, latency, and revision ratio.

## V. Conclusion

We proposed TraceCourt, a proof-carrying multi-agent court simulation framework that adds procedure, evidence, and law traces to SimCourt. TraceCourt upgrades court simulation from prompt-driven role-play to verifiable constrained generation. The implemented ProcGuard module is lightweight, backward compatible, and immediately usable for runtime advisory guidance, one-step revision, verified judgment briefing, and offline audit. Preliminary audit results reveal substantial verifiability risks in existing transcripts, motivating full online experiments. More broadly, TraceCourt suggests a general design principle for high-stakes multi-agent generation: generated dialogue should carry machine-checkable proof traces.

## References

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
