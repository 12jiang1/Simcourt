# TraceCourt: Proof-Carrying Multi-Agent Court Simulation with Procedure and Evidence-Law Traces

## Abstract

Large language model based court simulation has recently shown promise for legal education and decision support. However, existing systems mainly optimize fluent role-playing and complete courtroom procedure, while leaving factual grounding, legal citation validity, and procedural legality weakly controlled. This limitation is critical in high-stakes legal simulation: an agent may produce a plausible transcript while introducing unsupported mitigation facts, unverifiable legal authorities, or procedurally improper questions. We propose TraceCourt, a proof-carrying multi-agent court simulation framework built on top of SimCourt. TraceCourt converts trial generation from free-form dialogue generation into constrained process generation over a procedure-evidence-law trace graph. It introduces a five-state procedural verifier, a legal citation normalizer and validator, a fact-grounding monitor, a leading-question detector, and a verified judgment brief injected before final sentencing. We implement TraceCourt as a lightweight ProcGuard module with three runtime modes: off, advisory, and revise. An offline audit on 50 existing SimCourt transcripts finds 1367 verified law traces, 509 unverified law traces, 1193 grounded fact traces, and 114 introduced key-fact traces, revealing that current court simulation still contains substantial verifiability risks. By giving the judge agent a verified decision substrate, TraceCourt is expected to improve both process-level legal quality and legal judgment prediction. The framework provides a general direction for auditable, controllable, and proof-carrying generation in high-stakes multi-agent systems.

## I. Introduction

Mock trial is an important method for legal education, professional training, and courtroom reasoning practice. Recent LLM-based agent systems make mock trials more scalable by assigning courtroom roles to autonomous agents and generating trial transcripts automatically. SimCourt is a representative system in this line of work. It models Chinese criminal trials as a five-stage procedure and introduces courtroom agents with profile, memory, strategy, and legal retrieval modules.

Despite these advances, court simulation remains insufficiently verifiable. A generated transcript may follow the apparent order of a real trial, but still contain legally harmful errors: the prosecutor may ask leading questions, the defense may introduce compensation or forgiveness not supported by evidence, the judge may cite unverifiable statutes, and the final judgment may rely on noisy dialogue rather than established facts. These issues are not merely stylistic. They directly affect process credibility, legal education value, and downstream legal judgment prediction.

We argue that the next step for court simulation is **proof-carrying generation**. In a legal setting, each important claim should be traceable to one of three sources: the procedural state, the case evidence, or a valid legal authority. Therefore, the trial record should not be evaluated only as text. It should be converted into a trace graph that records whether facts, numbers, laws, and procedure events are grounded or ungrounded.

This paper proposes TraceCourt, implemented as the ProcGuard module in the SimCourt codebase. TraceCourt adds a neuro-symbolic control layer around the existing agents. It provides runtime guidance, optional revision, offline audit, and a verified judgment brief for the final decision stage. The verified brief is especially important for performance improvement: it filters and organizes reliable facts and laws before sentencing, reducing the judge agent's exposure to unsupported claims.

Our contributions are:

1. We formulate court simulation as proof-carrying constrained generation over a procedure-evidence-law trace graph.
2. We implement a lightweight, dependency-free verifier that checks stage coverage, legal citations, factual grounding, numeric claims, and leading questions.
3. We integrate the verifier into SimCourt with advisory, revision, and verified-brief modes, preserving backward compatibility.
4. We provide an offline audit on 50 existing transcripts, showing that current simulations are procedurally complete but still contain substantial citation and grounding risks.

## II. The Proposed Method

### A. Overview

TraceCourt wraps the original SimCourt generation loop with two verification points. Before generation, it provides stage- and role-aware instructions. After generation, it audits the candidate utterance and can request one revision if the utterance is risky. Before final judgment, it builds a verified judgment brief from the accumulated transcript and the original case material.

This design is intentionally modular. The underlying LLM, role prompts, and trial stages remain unchanged. The contribution is a verifiable control layer that can be ablated independently.

### B. Procedure Trace

TraceCourt formalizes the Chinese criminal trial as five ordered states: trial preparation, court investigation, evidence presentation and cross-examination, court debate, and final statement/judgment. The procedure verifier checks whether all states appear and whether the transcript follows a monotonic order. It also checks minimal legal markers such as rights notice, recusal inquiry, cross-examination, and final statement.

### C. Evidence-Law Trace Graph

For each utterance, TraceCourt creates trace items:

- procedure traces: covered or missing stages;
- law traces: verified or unverified legal citations;
- fact traces: grounded or introduced key legal facts;
- number traces: grounded or introduced numeric facts.

This graph is the main technical novelty. It provides a machine-readable proof layer above the generated text. It can be used for offline evaluation, runtime correction, reward modeling, or future supervised fine-tuning.

### D. Legal Citation Verification

Generated legal references often differ in surface form. For example, a model may output `刑法第133条之一`, while the law repository stores `中华人民共和国刑法第一百三十三条之一`. TraceCourt normalizes short law names, Arabic article numbers, and bracket variants in judicial interpretations. The normalized candidates are checked against the local statute repository.

### E. Fact and Numeric Grounding

TraceCourt monitors high-impact facts such as compensation, victim forgiveness, voluntary surrender, confession, prior record, alcohol concentration, confession and punishment acceptance, administrative penalty, and fine. If such a fact appears without support in the original case material or previous transcript, the system marks it as introduced. Numeric facts such as imprisonment duration, fine amount, alcohol concentration, and loss amount are also traced because they affect legal judgment prediction.

### F. Leading-Question Control

In court investigation, prosecutor and defense questions are checked for induction patterns. Questions that insert the target fact and ask the defendant to confirm it are flagged. This directly addresses lawful questioning, one of the weaknesses observed in current simulation systems.

### G. Verified Judgment Brief

Before the final judgment, TraceCourt builds a compact brief containing:

1. verified factual anchors extracted from case materials;
2. verified legal authorities cited in the transcript;
3. unresolved risks such as unverified laws or unsupported facts;
4. sentencing constraints.

The judge agent receives this brief together with the original prompt. This is expected to improve legal judgment prediction by reducing dependence on noisy long-context dialogue and unsupported mitigation/aggravation facts.

## III. Experiments

### A. Implementation

TraceCourt is implemented in `simcourt_guard.py` and integrated into `main.py` and `multirun.py`. It supports three runtime modes:

- `off`: original SimCourt;
- `advisory`: prompt-level guidance;
- `revise`: prompt guidance plus one verification-triggered rewrite.

We also provide `experiments/procguard_experiment.py` for offline audit.

### B. Offline Audit Setup

We audit 50 SimCourt process-evaluation transcripts. The corresponding anonymized case materials are used as grounding sources, and `resource/law.json` is used as the statute repository. This experiment does not claim final performance improvement; instead, it identifies the exact error channels that TraceCourt is designed to control.

### C. Offline Audit Results

| Metric | Value |
|---|---:|
| Transcripts audited | 50 |
| Average ProcGuard score | 46.48 |
| Fact-grounding findings | 603 |
| Legal-citation findings | 509 |
| Leading-question findings | 9 |
| Verified law traces | 1367 |
| Unverified law traces | 509 |
| Grounded fact traces | 1193 |
| Introduced key-fact traces | 114 |
| Grounded numeric traces | 6590 |
| Introduced numeric traces | 565 |

The results show that existing SimCourt outputs usually preserve the five-stage procedure, but the generated legal content still contains many citation and grounding risks. This justifies a proof-carrying control layer rather than a purely prompt-based extension.

### D. Expected Online Evaluation

The full submission should compare:

1. SimCourt;
2. SimCourt + advisory TraceCourt;
3. SimCourt + revise TraceCourt;
4. SimCourt + verified judgment brief only;
5. full TraceCourt.

Primary metrics should include imprisonment relative error and hit rate, probation accuracy, fine accuracy, human expert process preference, legal citation accuracy, unsupported-fact rate, leading-question rate, and inference cost.

We expect TraceCourt to improve performance through two mechanisms. First, advisory/revision reduces local utterance risks, increasing expert preference in legal process evaluation. Second, the verified judgment brief gives the judge a cleaner factual and legal basis, improving downstream legal judgment prediction.

## IV. Conclusion

We proposed TraceCourt, a proof-carrying multi-agent court simulation framework that adds procedure, evidence, and law traces to LLM-based trial generation. TraceCourt upgrades SimCourt from prompt-driven courtroom role-play to verifiable constrained generation. The implemented ProcGuard module is lightweight, backward compatible, and immediately usable for offline audit and guarded generation. Preliminary audit results reveal substantial verifiability risks in existing transcripts, motivating full online experiments. More broadly, TraceCourt points to a general paradigm for high-stakes multi-agent generation: generated dialogue should carry machine-checkable proof traces.
