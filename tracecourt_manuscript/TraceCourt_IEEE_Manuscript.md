# TraceCourt: Proof-Carrying Multi-Agent Court Simulation with Procedure, Evidence, and Law Traces

## Abstract

LLM-based court simulation can make legal education, trial rehearsal, and legal judgment prediction more accessible, but simulated proceedings are only useful when their procedure, evidentiary basis, and legal authorities can be inspected. Existing legal judgment predictors emphasize final labels, while recent courtroom agents emphasize adversarial dialogue; neither line makes each generated turn carry explicit proof of procedural and legal validity. This paper proposes **TraceCourt**, a proof-carrying extension of SimCourt for Chinese criminal trial simulation. TraceCourt preserves SimCourt's five-role, five-stage courtroom pipeline and adds a deterministic ProcGuard layer that normalizes transcript turns, audits stage order, verifies statutory citations against a law repository, grounds material facts and numeric claims in case materials, detects leading-question patterns, and builds a verified judgment brief before sentencing. On the original SimCourt benchmark, SimCourt reports the strongest imprisonment relative error, probation accuracy, and fine accuracy among LLM baselines and courtroom-agent baselines. Our offline TraceCourt audit over 50 SimCourt process-evaluation transcripts produced 8,150 trace items, including 1,367 verified law citations, 509 unverified citations, 1,193 grounded facts, 114 introduced fact claims, 6,590 grounded numeric mentions, and 565 introduced numeric mentions. These results do not yet establish end-to-end online accuracy gains; instead, they show that proof-carrying traces expose risks that aggregate judgment metrics hide.

## I. Introduction

Courts are procedural institutions, not only text-generation settings. A criminal trial contains role-specific speech acts, temporal constraints, rights notices, evidentiary challenges, legal objections, and judgment reasoning. A simulator that predicts a plausible sentence while skipping allocution, inventing mitigating facts, or citing a non-existent legal provision is not a faithful courtroom simulator. This is a central problem for LLM-based legal systems, where high fluency can obscure unsupported legal conclusions and hallucinated citations [1], [2].

Legal judgment prediction (LJP) has long modeled the mapping from fact descriptions to charges, statutes, and penalties [3]-[6]. These models are valuable for benchmarking legal NLP, but they compress the case into a final prediction. Recent LLM systems expand the scope: LegalBench and LawBench measure legal reasoning behaviors [7], [8], legal LLMs add domain corpora and retrieval [9]-[12], and multi-agent frameworks simulate legal debate [13], [14]. SimCourt advances this direction by modeling Chinese criminal trials with five courtroom roles and five stages, then evaluating both LJP outcomes and trial-process fidelity [15].

The remaining gap is verifiability. A simulated trial is a long, multi-turn artifact. It should be possible to ask: Did the judge announce the defendant's rights? Did the prosecutor ask a leading question during investigation? Did the judgment cite a statute that exists in the local law repository? Did the final sentence rely on compensation, confession, surrender, or forgiveness when those facts were absent from the case materials? Standard LLM prompting, retrieval-augmented generation, and agent reflection reduce some failures, but they do not produce a structured audit record for every procedural and legal assertion [16]-[20].

TraceCourt addresses this gap by treating each simulated courtroom turn as a claim-bearing event. It adds a deterministic guard layer to SimCourt that constructs procedure, law, fact, number, and question traces. The core insight is that courtroom simulation should be **proof carrying**: each important generated assertion should be either grounded in the input case, verified against the law repository, or explicitly flagged as an unresolved risk. This idea is inspired by proof-carrying code [21], but adapted to legal text generation: the generator remains an LLM-driven multi-agent simulator, while the verifier is a lightweight, inspectable module.

This paper makes four contributions:

- We propose TraceCourt, a proof-carrying extension of SimCourt that adds procedure, law, evidence, numeric, and questioning traces to multi-agent court simulation.
- We implement ProcGuard as a deterministic verifier integrated into SimCourt with `off`, `advisory`, and `revise` modes, plus an offline audit pipeline for stored transcripts.
- We report an offline audit of 50 SimCourt trial transcripts, showing that aggregate LJP quality can coexist with hundreds of unverified citations and introduced factual or numeric claims.
- We provide a reproducible research plan for online TraceCourt evaluation and explicitly mark unimplemented experiments rather than claiming unsupported accuracy gains.

## II. Related Work

### A. Legal Judgment Prediction and Legal Datasets

Early LJP datasets and models, such as CAIL2018, TopJudge, and multi-perspective bi-feedback networks, define legal reasoning as prediction over statutes, charges, and penalty terms [3]-[5]. Later work adds contrastive case relations, legal syllogism prompting, and larger retrieval corpora such as LeCaRDv2 [6], [22], [23]. These methods improve final decision prediction but generally lack a transcript-level account of courtroom procedure and evidentiary exchange.

### B. Legal LLMs and Legal Benchmarks

LegalBench and LawBench broaden legal evaluation beyond single-label prediction by testing statutory interpretation, rule application, and legal knowledge [7], [8]. ChatLaw, Lawyer LLaMA, LawGPT, DISC-LawLLM, and SaulLM show that domain adaptation and legal retrieval can improve legal-domain responses [9]-[12], [24]. However, legal-domain tuning alone does not guarantee that generated citations resolve to a known statute or that trial-stage speech acts obey procedural constraints.

### C. Multi-Agent Court Simulation

General LLM-agent systems use role prompting, memory, reflection, tool use, and multi-agent conversation to solve complex tasks [17], [18], [25]-[29]. AgentCourt simulates adversarial legal practice with evolvable lawyer agents, while AgentsCourt combines court debate, legal retrieval, and decision-making refinement [13], [14]. SimCourt differs by following the five stages of Chinese criminal procedure and evaluating process quality with human experts [15]. TraceCourt builds on SimCourt but changes the artifact under evaluation: the transcript is no longer only a dialogue; it is a dialogue plus an audit trace.

### D. Factuality, Retrieval, and Guardrails

Retrieval-augmented generation, ReAct, and Toolformer connect LLMs to external knowledge or tools [16]-[18]. SelfCheckGPT, FActScore, FacTool, RAGAS, ARES, and FEVER-style fact verification evaluate or detect unsupported content [19], [20], [30]-[33]. These approaches are general factuality tools. TraceCourt narrows the scope to the legal courtroom domain and makes the verifier aware of trial stages, legal citations, defendant rights, evidence presentation, and leading-question risks.

### E. Positioning

TraceCourt unifies three directions: SimCourt-style procedural multi-agent simulation, legal retrieval and citation verification, and factuality-oriented guardrails. Its novelty is not a new LLM backbone. It is a verifiable orchestration layer that makes the legal simulation auditable at the level of individual turns and final-judgment prerequisites.

## III. Proposed Method

### A. Overview

Given case materials \(x=(p,i,e,L)\), where \(p\) is the defendant profile, \(i\) is the indictment, \(e\) is evidence, and \(L\) is a local law repository, SimCourt generates a transcript \(T=\{u_1,\ldots,u_n\}\) through five stages: Trial Preparation, Trial Investigation, Presentation of Evidence, Trial Debate, and Final Statement/Judgment. Each turn \(u_t=(r_t,s_t,c_t)\) has a role \(r_t\), stage \(s_t\), and textual content \(c_t\). TraceCourt augments this process with a guard \(g\) that emits a report \(R=(F,Z,Q)\), where \(F\) is a set of findings, \(Z\) is a set of trace items, and \(Q\) is a scalar guard score.

Fig. 1 shows the full TraceCourt architecture. Case materials feed the SimCourt role agents; generated stage turns pass through the TraceCourt guard layer; the guard emits corrective hints, an auditable trace, and a verified judgment brief before the final judgment.

![Fig. 1: TraceCourt architecture generated from the SimCourt-based design brief.](assets/tracecourt_architecture_gpt.png)

### B. Notation

| Symbol | Definition |
| --- | --- |
| \(x\) | Input case materials: profile, indictment, evidence, and law repository |
| \(S\) | Ordered trial-stage set \(\{0,\ldots,4\}\) |
| \(A\) | Courtroom role set: judge, prosecutor, defense counsel, defendant, clerk |
| \(u_t\) | Transcript turn at index \(t\) |
| \(T\) | Full simulated trial transcript |
| \(F\) | Guard findings such as unsupported fact or unverified citation |
| \(Z\) | Proof trace items such as `law:verified` or `fact:introduced` |
| \(Q(T)\) | Transcript-level guard score |

### C. SimCourt Baseline Flow

TraceCourt inherits SimCourt's courtroom generator. The judge manages stage transitions, objections, debate focus, and final judgment. The prosecutor presents the indictment, questions the defendant, introduces evidence, and argues guilt. Defense counsel challenges facts, cross-examines evidence, and argues mitigation. The defendant responds to questions and gives the final statement. The clerk records proceedings. The repository implements this flow in `main.py`, while role prompts and stage tasks are stored in `settings/stage_prompt.json`.

The full SimCourt agent design includes profile, memory, planning, strategy, reflection, legal-article retrieval, and LegalOne-style similar-case retrieval. The simplified runtime keeps the procedural simulator usable while commenting out selected expensive planning and retrieval paths. TraceCourt is designed to operate with either runtime because it audits the transcript and case materials rather than relying on hidden model states.

### D. ProcGuard Trace Construction

ProcGuard converts each generated turn into typed checks. Fig. 2 summarizes the module-level design.

`[Fig. 2: ProcGuard module design. Transcript turns enter five deterministic checkers: stage-order checker, law-citation verifier, fact-grounding checker, numeric-grounding checker, and leading-question detector. Each checker emits findings and trace items. Findings can be converted into advisory prompt hints, one-pass revision hints, or final verified judgment briefs.]`

Procedure checking maps each stage label to an integer order:

\[
\pi(s)=
\begin{cases}
0,& s=\text{Preparation},\\
1,& s=\text{Court investigation},\\
2,& s=\text{Presentation of evidence},\\
3,& s=\text{Court debate},\\
4,& s=\text{Defendant statement}.\\
\end{cases}
\]

For adjacent turns \(u_{t-1},u_t\), ProcGuard flags a stage-order finding when \(\pi(s_t)<\pi(s_{t-1})\), excluding unknown stage labels. It also records whether essential procedure markers are present, including rights notice, recusal inquiry, evidence cross-examination, and final statement.

Law-citation verification extracts statutory mentions with a citation regular expression, normalizes article identifiers, and matches them against the local law repository. A citation is marked `law:verified` if it resolves to a known authority and `law:unverified` otherwise. This intentionally rejects fluent but unverifiable legal references.

Fact and numeric grounding compare generated claims with a grounding context \(C_t\), defined as the flattened case materials plus prior transcript turns. Let \(m(c_t)\) be a set of material fact markers and numeric expressions extracted from content \(c_t\). ProcGuard emits:

\[
z(m)=
\begin{cases}
\texttt{grounded},& m \in C_t,\\
\texttt{introduced},& m \notin C_t.
\end{cases}
\]

This check is conservative. It favors traceability over semantic recall and therefore may flag valid paraphrases. In law-facing systems, this tradeoff is acceptable for an audit layer because flagged findings can be reviewed by humans or future semantic verifiers.

Leading-question detection applies role- and stage-specific patterns to prosecutor and defense counsel questions during trial investigation. The detector focuses on interrogatives that suggest an expected answer, presuppose contested facts, or force confirmation. It does not replace human legal judgment; it identifies turns that deserve review.

### E. Advisory, Revise, and Verified-Brief Modes

TraceCourt has three integration modes. In `off` mode, SimCourt runs unchanged. In `advisory` mode, ProcGuard appends role- and stage-specific caution text to the LLM prompt, including recent context and risk categories relevant to the current turn. In `revise` mode, SimCourt first generates a candidate turn, ProcGuard audits that turn, and the system performs one bounded regeneration when the candidate contains serious findings. This bounded design avoids unbounded self-correction loops.

Before the final judgment, ProcGuard builds a verified judgment brief containing grounded facts, verified legal authorities, unresolved risks, and sentencing constraints. The final-judgment prompt is therefore conditioned on a compact, auditable case summary rather than only the raw accumulated dialogue.

### F. Objective and Complexity

TraceCourt is not trained with gradient descent. Its objective is an audit score:

\[
Q(T)=\max\left(0,100-\sum_{f_i\in F}w(f_i)\right),
\]

where \(w(f_i)\) is a severity-dependent penalty. The score is diagnostic rather than a substitute for legal validity.

Let \(|T|\) be transcript length, \(|L|\) the number of indexed legal authorities, \(k\) the number of regular-expression patterns, and \(m\) the number of extracted mentions. Procedure and leading-question checks are \(O(|T|k)\). Citation lookup is \(O(m)\) after repository indexing. Fact and numeric grounding are linear in extracted mentions and grounding-context string checks. Advisory and offline audit add no additional LLM calls. Revise mode adds at most one extra generation for a risky turn. [EXPERIMENT GAP: The repository does not yet contain measured online latency, token overhead, or revision-rate statistics for `advisory` and `revise` modes. Suggested implementation: log per-turn prompt tokens, completion tokens, guard runtime, number of revised turns, and wall-clock latency.]

## IV. Experiments

### A. Datasets and Metrics

**SimCourt LJP benchmark.** The SimCourt paper evaluates 200 first-instance, single-defendant criminal cases sampled from LeCaRDv2, covering 40 common charges with five cases per charge [15], [23]. The benchmark is inference-only; no train/validation/test split is reported for TraceCourt. Text resolution is not applicable. Metrics include imprisonment relative error

\[
\mathrm{RE}=\frac{|\hat{y}-y|}{\max(y,\epsilon)},
\]

imprisonment hit rate, probation relative error, probation accuracy, fine relative error, and fine accuracy.

**SimCourt process-evaluation benchmark.** The SimCourt paper evaluates 50 open trial videos from China Court Trial Online with 30 role-specific process aspects annotated by three legal experts. The reported inter-annotator agreement is Cohen's kappa = 0.702 [15]. Metrics are expert preference or satisfaction rates for role-stage behaviors.

**TraceCourt offline audit set.** We audited 50 stored SimCourt transcripts from the process-evaluation setting. Metrics are guard score, finding count by category and severity, and proof trace counts. A trace count is not an accuracy metric; it measures inspectability and risk exposure.

### B. Implementation Details

The implementation is a Python extension of the SimCourt repository. ProcGuard uses deterministic pattern matching, transcript normalization, law-repository lookup, and case-material string grounding. SimCourt itself uses LLM role agents, prompt templates, stage prompts, optional retrieval, and optional reflection as described in the original paper and repository.

[EXPERIMENT GAP: Hardware model, GPU memory, CUDA/PyTorch versions, random seeds, and repeated-run metadata are not recorded for the TraceCourt online modes. Suggested implementation: store a run manifest with hardware, software versions, LLM model identifier, decoding parameters, random seed, dataset hash, and law-repository hash for every experiment.]

### C. Comparison with Existing Methods

Table I reproduces the SimCourt LJP comparison from the supplied SimCourt paper. It establishes the baseline system that TraceCourt extends. Lower relative error is better; higher hit rate or accuracy is better.

**Table I: SimCourt LJP results on 200 LeCaRDv2-derived criminal cases.**

| Method | Imprisonment RE | Imprisonment HR | Probation RE | Probation Acc. | Fine RE | Fine Acc. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Llama-3-8B | 1.000 | 0.000 | 1.000 | 0.270 | 1.000 | 0.165 |
| Qwen-3-8B | 0.949 | 0.455 | 0.613 | 0.610 | 1.000 | 0.165 |
| GLM-4-9B | 0.569 | 0.705 | 0.613 | 0.505 | 1.000 | 0.165 |
| GPT-3.5-turbo | 0.492 | 0.710 | 0.574 | 0.665 | 0.946 | 0.445 |
| DeepSeek-v3 | 0.607 | 0.735 | 0.673 | 0.405 | 0.975 | 0.185 |
| ReAct and Tool | 0.517 | 0.815 | 0.707 | 0.585 | 0.996 | 0.225 |
| AgentCourt | 0.427 | 0.850 | 0.458 | 0.705 | 1.271 | 0.670 |
| AgentsCourt | 0.427 | 0.800 | 0.470 | 0.715 | 0.949 | 0.680 |
| PLJP | 0.424 | 0.830 | 0.408 | 0.685 | 1.101 | 0.495 |
| **SimCourt** | **0.350** | **0.880** | 0.410 | **0.730** | **0.770** | **0.835** |

Table II reports the offline TraceCourt audit. These measurements expose transcript-level verification risks that are invisible in Table I.

**Table II: Offline ProcGuard audit over 50 SimCourt process-evaluation transcripts.**

| Metric | Value |
| --- | ---: |
| Files audited | 50 |
| Average guard score | 46.48 |
| Minimum guard score | 0.00 |
| Maximum guard score | 96.00 |
| `fact_grounding` findings | 603 |
| `legal_citation` findings | 509 |
| `leading_question` findings | 9 |
| Warning findings | 590 |
| Info findings | 531 |
| `law:verified` trace items | 1,367 |
| `law:unverified` trace items | 509 |
| `fact:grounded` trace items | 1,193 |
| `fact:introduced` trace items | 114 |
| `number:grounded` trace items | 6,590 |
| `number:introduced` trace items | 565 |
| `procedure:covered` trace items | 250 |

The largest risk category is legal citation. A trial transcript can sound legally sophisticated while citing statutory provisions that the local repository cannot verify. Numeric claims also deserve attention because sentencing, fines, loss amounts, and time periods often determine legal consequences. The 565 introduced numeric mentions show why final judgments need trace-aware review.

[EXPERIMENT GAP: The repository does not yet contain a main results table comparing TraceCourt online modes against at least five competitors across both the LJP benchmark and process-evaluation benchmark. Suggested implementation: evaluate SimCourt-off, TraceCourt-advisory, TraceCourt-revise, AgentCourt, AgentsCourt, ReAct+Tool, DeepSeek-v3, and PLJP on LJP metrics and expert process metrics.]

### D. Ablation Studies

The SimCourt paper includes ablations for trial stages, memory, and strategy. Table III reproduces the reported LJP ablations.

**Table III: SimCourt ablations on the 200-case LJP benchmark.**

| Variant | Imprisonment RE | Imprisonment HR | Probation RE | Probation Acc. | Fine RE | Fine Acc. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SimCourt | 0.350 | 0.880 | 0.410 | 0.730 | 0.770 | 0.835 |
| w/o stages 1-4 | 0.413 | 0.870 | 0.443 | 0.505 | 0.937 | 0.680 |
| w/o stages 1-3 | 0.449 | 0.875 | 0.467 | 0.710 | 0.788 | 0.790 |
| w/o Memory | 0.370 | 0.850 | 0.452 | 0.695 | 1.044 | 0.830 |
| w/o Strategy | 0.424 | 0.875 | 0.426 | 0.660 | 0.860 | 0.675 |

These ablations support the claim that SimCourt's full procedure, memory, and strategy components contribute to final prediction quality. They do not isolate TraceCourt's guard modules.

[EXPERIMENT GAP: TraceCourt-specific ablations are not implemented. Suggested implementation: compare (i) no guard, (ii) advisory only, (iii) revise only, (iv) verified brief only, (v) citation checker removed, (vi) fact checker removed, (vii) numeric checker removed, and (viii) leading-question checker removed. Each ablation should report LJP metrics, process expert scores, guard findings, revision rate, and latency.]

[EXPERIMENT GAP: Efficiency comparison with parameters, FLOPs, and FPS is not directly applicable to deterministic transcript auditing and API-based LLM generation, and the repository does not include comparable runtime logs. Suggested implementation: report trainable parameters for local LLM baselines when applicable, LLM call count, prompt/completion tokens, guard CPU time, wall-clock latency per trial, and dollar cost per simulated trial.]

### E. Failure Cases and Further Analysis

TraceCourt is expected to underperform or over-flag in three situations. First, paraphrased facts may be marked as introduced when the literal phrase does not appear in the grounding context. Second, a legally valid citation may be marked unverified if the local repository lacks the relevant statute or uses a different normalization. Third, leading-question legality is context-sensitive, so shallow patterns cannot distinguish all coercive, compound, or rehabilitative questions.

The SimCourt paper also reports procedural weaknesses that motivate TraceCourt: lower judge neutrality and cross-examination legality scores, limited prosecutor lawful-questioning advantage, and unstable legal citation or reasoning despite retrieval. TraceCourt does not solve these weaknesses by itself; it makes them easier to locate, count, and route to revision.

## V. Conclusion

TraceCourt reframes LLM-based court simulation as a proof-carrying generation problem. It keeps SimCourt's five-role, five-stage criminal trial simulator and adds deterministic procedure, evidence, law, numeric, and questioning traces.

The main findings are:

- SimCourt provides a strong baseline for Chinese criminal trial simulation and reports the best LJP results among multiple LLM, tool, and courtroom-agent competitors on the 200-case benchmark.
- Offline ProcGuard audit over 50 SimCourt transcripts found 8,150 trace items and exposed hundreds of unverified legal citations and introduced factual or numeric claims.
- TraceCourt currently supports audit, advisory prompting, bounded revision, and verified judgment briefs, but online accuracy and efficiency gains remain unmeasured.

Limitations remain substantial. The current guard uses deterministic patterns and string grounding, which improves inspectability but cannot replace legal entailment, statutory hierarchy modeling, or human legal review. The law repository bounds citation verification. The online modes require controlled evaluation before any claim of end-to-end improvement.

Future work should add semantic entailment for evidence grounding, versioned legal authority graphs for statute and case-law verification, and a full online benchmark with expert process review. A stronger TraceCourt evaluation should also measure whether trace-aware revision reduces unverified citations and introduced facts without damaging adversarial realism or judgment accuracy.

## References

[1] M. Dahl, V. Magesh, M. Suzgun, and D. E. Ho, "Large Legal Fictions: Profiling Legal Hallucinations in Large Language Models," *Journal of Legal Analysis*, vol. 16, no. 1, pp. 64-93, 2024. [Online]. Available: https://academic.oup.com/jla/article/16/1/64/7699227

[2] Stanford HAI, "Hallucinating Law: Legal Mistakes with Large Language Models are Pervasive," 2024. [Online]. Available: https://hai.stanford.edu/news/hallucinating-law-legal-mistakes-large-language-models-are-pervasive

[3] C. Xiao et al., "CAIL2018: A Large-Scale Legal Dataset for Judgment Prediction," arXiv:1807.02478, 2018. [Online]. Available: https://arxiv.org/abs/1807.02478

[4] H. Zhong, Z. Guo, C. Tu, C. Xiao, Z. Liu, and M. Sun, "Legal Judgment Prediction via Topological Learning," in *Proc. EMNLP*, 2018, pp. 3540-3549. [Online]. Available: https://aclanthology.org/D18-1390/

[5] W. Yang, W. Jia, X. Zhou, and Y. Luo, "Legal Judgment Prediction via Multi-Perspective Bi-Feedback Network," in *Proc. IJCAI*, 2019, pp. 4085-4091. [Online]. Available: https://www.ijcai.org/Proceedings/2019/567

[6] Z. Liu et al., "Augmenting Legal Judgment Prediction with Contrastive Case Relations," in *Proc. COLING*, 2022. [Online]. Available: https://aclanthology.org/2022.coling-1.235/

[7] N. Guha et al., "LegalBench: A Collaboratively Built Benchmark for Measuring Legal Reasoning in Large Language Models," in *NeurIPS Datasets and Benchmarks*, 2023. [Online]. Available: https://openreview.net/forum?id=WqSPQFxFRC

[8] Z. Fei et al., "LawBench: Benchmarking Legal Knowledge of Large Language Models," arXiv:2309.16289, 2023. [Online]. Available: https://arxiv.org/abs/2309.16289

[9] J. Cui, Z. Li, Y. Yan, B. Chen, and L. Yuan, "ChatLaw: Open-Source Legal Large Language Model with Integrated External Knowledge Bases," arXiv:2306.16092, 2023. [Online]. Available: https://arxiv.org/abs/2306.16092

[10] Q. Huang, M. Tao, C. Zhang, Z. An, C. Jiang, Z. Chen, Z. Wu, and Y. Feng, "Lawyer LLaMA Technical Report," arXiv:2305.15062, 2023. [Online]. Available: https://arxiv.org/abs/2305.15062

[11] Z. Zhou, J.-X. Shi, P.-X. Song, X.-W. Yang, Y.-X. Jin, L.-Z. Guo, and Y.-F. Li, "LawGPT: A Chinese Legal Knowledge-Enhanced Large Language Model," arXiv:2406.04614, 2024. [Online]. Available: https://arxiv.org/abs/2406.04614

[12] S. Yue et al., "DISC-LawLLM: Fine-tuning Large Language Models for Intelligent Legal Services," arXiv:2309.11325, 2023. [Online]. Available: https://arxiv.org/abs/2309.11325

[13] G. Chen et al., "AgentCourt: Simulating Court with Adversarial Evolvable Lawyer Agents," arXiv:2408.08089, 2024. [Online]. Available: https://arxiv.org/abs/2408.08089

[14] Z. He et al., "AgentsCourt: Building Judicial Decision-Making Agents with Court Debate Simulation and Legal Knowledge Augmentation," arXiv:2403.02959, 2024. [Online]. Available: https://arxiv.org/abs/2403.02959

[15] K. Zhang et al., "Chinese Court Simulation with LLM-Based Agent System," arXiv:2508.17322, 2025. [Online]. Available: https://arxiv.org/abs/2508.17322

[16] P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," in *Proc. NeurIPS*, 2020. [Online]. Available: https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html

[17] S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," in *Proc. ICLR*, 2023. [Online]. Available: https://openreview.net/forum?id=WE_vluYUL-X

[18] T. Schick et al., "Toolformer: Language Models Can Teach Themselves to Use Tools," in *Proc. NeurIPS*, 2023. [Online]. Available: https://proceedings.neurips.cc/paper/2023/hash/d842425e4bf79ba039352da0f658a906-Abstract-Conference.html

[19] P. Manakul, A. Liusie, and M. J. F. Gales, "SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models," in *Proc. EMNLP*, 2023. [Online]. Available: https://arxiv.org/abs/2303.08896

[20] S. Min et al., "FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation," in *Proc. EMNLP*, 2023. [Online]. Available: https://arxiv.org/abs/2305.14251

[21] G. C. Necula, "Proof-Carrying Code," in *Proc. POPL*, 1997. [Online]. Available: https://dblp.org/rec/conf/popl/Necula97

[22] J. Yu et al., "Legal Syllogism Prompting: Teaching Large Language Models for Legal Judgment Prediction," arXiv:2307.08321, 2023. [Online]. Available: https://arxiv.org/abs/2307.08321

[23] Y. Ma et al., "LeCaRDv2: A Large-Scale Chinese Legal Case Retrieval Dataset," arXiv:2310.17609, 2023. [Online]. Available: https://arxiv.org/abs/2310.17609

[24] P. Colombo et al., "SaulLM-7B: A Pioneering Large Language Model for Law," arXiv:2403.03883, 2024. [Online]. Available: https://arxiv.org/abs/2403.03883

[25] J. S. Park et al., "Generative Agents: Interactive Simulacra of Human Behavior," in *Proc. UIST*, 2023. [Online]. Available: https://research.google/pubs/generative-agents-interactive-simulacra-of-human-behavior/

[26] G. Li et al., "CAMEL: Communicative Agents for Mind Exploration of Large Language Model Society," in *Proc. NeurIPS*, 2023. [Online]. Available: https://proceedings.neurips.cc/paper/2023/hash/a3621ee907def47c1b952ade25c67698-Abstract-Conference.html

[27] N. Shinn et al., "Reflexion: Language Agents with Verbal Reinforcement Learning," in *Proc. NeurIPS*, 2023. [Online]. Available: https://papers.nips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html

[28] Q. Wu et al., "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation," arXiv:2308.08155, 2023. [Online]. Available: https://arxiv.org/abs/2308.08155

[29] Z. Xi et al., "The Rise and Potential of Large Language Model Based Agents: A Survey," arXiv:2309.07864, 2023. [Online]. Available: https://arxiv.org/abs/2309.07864

[30] L. Chern et al., "FacTool: Factuality Detection in Generative AI - A Tool Augmented Framework for Multi-Task and Multi-Domain Scenarios," arXiv:2307.13528, 2023. [Online]. Available: https://arxiv.org/abs/2307.13528

[31] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, "RAGAS: Automated Evaluation of Retrieval Augmented Generation," arXiv:2309.15217, 2023. [Online]. Available: https://arxiv.org/abs/2309.15217

[32] T. Saad-Falcon et al., "ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems," arXiv:2311.09476, 2023. [Online]. Available: https://arxiv.org/abs/2311.09476

[33] J. Thorne et al., "FEVER: A Large-Scale Dataset for Fact Extraction and VERification," in *Proc. NAACL-HLT*, 2018. [Online]. Available: https://fever.ai/resources.html

[34] Y. Bai et al., "Constitutional AI: Harmlessness from AI Feedback," arXiv:2212.08073, 2022. [Online]. Available: https://arxiv.org/abs/2212.08073
