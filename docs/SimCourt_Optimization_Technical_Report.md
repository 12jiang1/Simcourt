# SimCourt Optimization Technical Report

## 1. Scope and Evidence Base

This report reviews the current SimCourt project with the objective of improving
legal judgment prediction, trial-process quality, and robustness.  The review is
based on the current worktree, including the simulation runtime, agent modules,
stored judgment-prediction outputs, process-evaluation artifacts, and the
implemented ProcGuard/TraceCourt guard layer.

The repository now also includes an offline aggregation utility:

- `experiments/evaluate_artifacts.py`
- `experiments/evaluation_summary.json`
- `docs/SimCourt_Evaluation_Artifact_Summary.md`

These artifacts recompute aggregate metrics from local JSON outputs without
calling any external LLM API.  They should be treated as the current reproducible
baseline for subsequent optimization experiments.

## 2. Original Project Summary

SimCourt is a multi-agent criminal-trial simulator.  It models a Chinese
criminal proceeding as a five-stage process: trial preparation, court
investigation, evidence presentation and cross-examination, court debate, and
final statement/judgment.  The system assigns roles to a judge, prosecutor,
defense counsel, defendant, and clerk.  The intended research objective is to
produce realistic trial interactions that can improve legal education, process
evaluation, and downstream legal judgment prediction.

The repository contains two runtime levels.  The README states that `main.py`
and `agent.py` are simplified demo versions, while `main_full.py` and
`agent_full.py` preserve heavier reflection, memory, and strategy behavior.  The
current runtime adds a ProcGuard/TraceCourt layer through `simcourt_guard.py` and
`--guard_mode off|advisory|revise`, enabling deterministic audit, advisory
prompting, bounded revision, and verified judgment briefs before final judgment.

## 3. Current Quantitative Status

### 3.1 Legal Judgment Prediction

The local LJP artifact aggregation covers 200 matched cases for most methods.
The strongest current SimCourt result is competitive but not yet decisive.

| Method | Cases | Term MAE months | Term within 3 months | Fine exact | Reprieve exact | Joint exact |
|---|---:|---:|---:|---:|---:|---:|
| SimCourt/from_court | 200 | 7.087 | 0.4949 | 0.4100 | 0.5000 | 0.0700 |
| Deepseek-V3 direct | 200 | 8.189 | 0.4388 | 0.1600 | 0.2100 | 0.0150 |
| AgentsCourt/case_refine_result | 200 | 8.677 | 0.3641 | 0.2150 | 0.4950 | 0.0300 |
| PLJP/result_tot | 200 | 9.195 | 0.4205 | 0.2500 | 0.4200 | 0.0300 |

Interpretation: SimCourt improves over direct LLM and several stored baselines
on term MAE, fine exactness, reprieve exactness, and joint exactness.  However,
joint exactness remains only 7%, and term MAE remains approximately seven
months.  This leaves substantial room for improvement in final sentencing,
probation, and fine calibration.

### 3.2 Trial-Process Evaluation

Existing pairwise LLM evaluation statistics show strong process-generation
ability.

| Comparison | Dimensions | SimCourt preferred | Tie | Opponent preferred | SimCourt share |
|---|---:|---:|---:|---:|---:|
| SimCourt vs. human trial transcript | 30 | 1179 | 188 | 133 | 0.7860 |
| SimCourt vs. AgentCourt | 6 | 262 | 6 | 32 | 0.8733 |
| SimCourt vs. AgentsCourt | 6 | 264 | 2 | 34 | 0.8800 |

Interpretation: the simulated process is already preferred on many
surface-quality and role-quality dimensions.  The main remaining weakness is not
whether the trial looks complete, but whether each legal claim is verifiable and
whether the final judgment uses only established facts.

### 3.3 ProcGuard Offline Audit

The current ProcGuard audit over 50 process-evaluation transcripts reports:

| Audit item | Value |
|---|---:|
| Files audited | 50 |
| Average score | 46.48 |
| Legal-citation findings | 509 |
| Fact-grounding findings | 603 |
| Leading-question findings | 9 |
| Verified law traces | 1367 |
| Unverified law traces | 509 |
| Grounded fact traces | 1193 |
| Introduced key-fact traces | 114 |
| Grounded numeric traces | 6590 |
| Introduced numeric traces | 565 |

Interpretation: SimCourt is procedurally rich, but verifiability is a core
bottleneck.  Unsupported mitigation facts, unverifiable law citations, and new
numeric assertions can directly distort sentencing.

## 4. Main Limitations and Bottlenecks

### 4.1 Simplified Runtime Disables Key Research Modules

The simplified `agent.py` sets strategy, questions, initial retrieval results,
and judge debate focus to empty values in several preparation paths.  The
`reflect_and_summary` method in `main.py` returns immediately, and `Agent.update_evidence`
also returns immediately.  As a result, the active demo runtime often behaves as
a prompt-driven dialogue generator rather than a fully stateful legal reasoning
system.

This affects all three objectives:

- Judgment prediction loses structured debate focus and verified sentencing
  facts.
- Process quality depends on repeated natural-language prompt instructions
  rather than a maintained procedural state.
- Generalization is weak because case-specific strategy is not updated from
  evidence and cross-examination outcomes.

### 4.2 Evidence State Is Not a First-Class Data Structure

Evidence currently flows mostly as raw strings in prompts.  The system lacks a
typed evidence ledger with evidence IDs, source party, proof purpose, disputed
status, admitted status, and supported facts.  This causes several downstream
problems:

- cross-examination cannot reliably target specific evidence;
- the judge cannot distinguish admitted evidence from merely mentioned evidence;
- final judgment prompts receive long noisy context rather than a verified fact
  table;
- ProcGuard can only perform conservative lexical grounding rather than
  entailment over evidence items.

### 4.3 Judgment Generation Is Under-Constrained

The final judge prompt asks for imprisonment, probation, fine, and judgment-book
content, but it does not enforce a machine-readable schema before natural
language generation.  Stored results show this weakness: SimCourt has better
term MAE than direct baselines, but only 7% joint exactness.  The system needs a
separate structured decision stage before writing the final judgment text.

### 4.4 Evaluation Is Fragmented

Before the added aggregation harness, result metrics were scattered across
prediction JSONs, process-evaluation statistics, and guard summaries.  Some
evaluation scripts hard-code model endpoints or API keys and depend on online
LLM calls.  Pairwise LLM evaluation also truncates trial content, which may
under-evaluate later-stage reasoning and over-emphasize early transcript style.

### 4.5 Guarding Is Useful but Still Lexical

ProcGuard currently provides a strong deterministic baseline, but fact grounding
is mostly string-based.  It can over-flag paraphrases and under-detect semantic
contradictions.  Citation verification is bounded by `resource/law.json`, and
the leading-question detector is based on surface patterns.  These choices make
the method lightweight, but they should be upgraded for publishable performance
claims.

### 4.6 Robustness and Generalization Are Not Systematically Tested

The repository has 200 LJP cases and 50 process-evaluation cases in the
reported artifacts.  There is no unified robustness suite for counterfactual
facts, missing evidence, noisy evidence, ambiguous legal provisions, cross-model
transfer, or random-seed variance.  This makes it difficult to show that gains
come from better legal reasoning rather than model or prompt idiosyncrasies.

## 5. Improvement Strategy by Module

### 5.1 Court Runtime and Stage Controller

Redesign `CourtSimulation` around an explicit state object:

- `case_profile`: defendant profile, charges, indictment, evidence metadata.
- `stage_state`: current stage, required procedural checklist, completed
  markers, allowed speaker actions.
- `trial_record`: immutable turn list with role, stage, action type, claims,
  cited evidence IDs, cited law IDs, and generated text.
- `decision_state`: admitted facts, disputed facts, verified laws, sentencing
  candidates, unresolved risks.

Recommended code direction:

- Keep `main.py` backward-compatible, but add a `CourtState` dataclass module.
- Replace `response[0] == "yes"` style control with structured action labels
  generated and parsed before text is appended to the transcript.
- Make stage transitions validate required procedure markers before advancing.
- Persist the state object in saved logs, not only role/content text.

### 5.2 Evidence Ledger and Fact Grounding

Create a structured evidence ledger before trial generation:

| Field | Purpose |
|---|---|
| `evidence_id` | stable reference in all prompts and traces |
| `party` | prosecution or defense |
| `source_type` | confession, witness, document, appraisal, physical evidence |
| `proof_purpose` | what fact the evidence is intended to prove |
| `fact_atoms` | normalized factual claims extracted from the evidence |
| `status` | unpresented, presented, disputed, admitted, excluded |
| `risks` | missing source, weak relevance, legality issue |

Recommended code direction:

- Add `evidence_ledger.py` or extend `simcourt_guard.py` with evidence atom
  extraction.
- Update `update_evidence` so it actually records evidence status across all
  agents.
- Require prosecutor and defense turns to cite evidence IDs when making factual
  claims.
- Build final judgment facts only from admitted or judge-resolved evidence.

### 5.3 Agent Memory, Strategy, and Debate Focus

Restore the full system's useful statefulness without making the demo too slow.
The key is to avoid free-form memory and instead use compact JSON summaries.

Recommended structure:

- `role_goal`: desired legal outcome and constraints.
- `strategy_items`: claim, support, risk, next action.
- `question_bank`: target fact, evidence support, allowed question form.
- `debate_focus`: issue, parties' positions, evidence status, judge resolution.

Recommended code direction:

- Re-enable `reflect_and_summary` behind a low-cost mode that uses short
  summaries after each stage.
- Use ProcGuard findings as inputs to reflection.  A role should revise strategy
  when it introduces an unsupported fact or unverifiable citation.
- Store judge debate focus as structured issue objects rather than a raw string.

### 5.4 TraceCourt/ProcGuard Enhancement

ProcGuard should become the central performance-improvement layer, not merely an
audit script.

Recommended upgrades:

- Replace lexical fact checks with hybrid grounding: exact match, fuzzy match,
  embedding retrieval, and small legal-entailment classification.
- Extend citation verification into a legal authority graph with law version,
  statute hierarchy, judicial interpretation, and article aliases.
- Add numeric constraint checking: alcohol concentration, loss amount, injury
  level, imprisonment range, probation eligibility, and fine bounds.
- Score each candidate turn with risk severity and feed high-risk findings into
  a structured revision prompt.
- Separate final judgment numeric claims from evidentiary numeric claims, so
  sentencing numbers are evaluated by legal calibration rather than treated as
  ordinary introduced facts.

### 5.5 Legal Judgment Prediction Pipeline

Split judgment prediction into two phases:

1. Structured decision prediction:
   - charge;
   - imprisonment months or special penalty class;
   - probation applicability and duration;
   - fine amount;
   - confiscation/restitution obligations;
   - supporting fact/law IDs.
2. Judgment text realization:
   - generate the court-style judgment only after the structured decision passes
     validation.

Recommended code direction:

- Add a constrained JSON output schema for final judgment.
- Use a sentencing calibrator by charge category.  For each charge, estimate
  empirical ranges from training cases and similar cases; reject outputs outside
  plausible ranges unless justified.
- Add self-consistency only at the structured-decision level, not the whole
  transcript level, to reduce cost.
- Compare four variants: raw transcript, verified brief only, evidence ledger
  only, and full TraceCourt.

### 5.6 Evaluation System

The new `experiments/evaluate_artifacts.py` should become the entry point for
offline metrics.  It should be extended with:

- bootstrap confidence intervals;
- per-charge metrics;
- calibration curves for imprisonment, probation, and fine;
- citation verification rate and unsupported-fact rate per 1,000 turns;
- regression checks against stored baseline metrics.

Recommended code direction:

- Move hard-coded API credentials out of evaluation scripts.
- Store every experiment in a manifest with model, prompt version, guard mode,
  random seed, date, case split, and cost.
- Add a `make evaluate` or documented command that regenerates all summary
  tables from local artifacts.

## 6. Experimental Settings and Metrics

### 6.1 Experimental Conditions

Use the same case IDs across all conditions:

1. SimCourt baseline with `guard_mode=off`.
2. SimCourt + advisory ProcGuard.
3. SimCourt + revise ProcGuard.
4. SimCourt + verified judgment brief only.
5. Full TraceCourt: evidence ledger, structured memory, advisory/revision, and
   verified judgment decision schema.
6. Ablations: without memory, without strategy, without evidence ledger, without
   citation verification, without numeric constraints, without final verified
   brief.

### 6.2 Legal Judgment Prediction Metrics

Primary metrics:

- imprisonment MAE and RMSE in months;
- exact imprisonment match;
- imprisonment within 1, 3, and 6 months;
- probation applicability accuracy and probation-duration MAE;
- fine exact match, relative error, and log-scale MAE;
- charge accuracy and law-article accuracy where labels are available;
- joint exact match over imprisonment, probation, and fine.

Secondary metrics:

- per-charge term MAE;
- severe-error rate, e.g. wrong special penalty class or imprisonment error
  above 24 months;
- structured-decision validity rate;
- final judgment parse success rate.

### 6.3 Trial-Process Metrics

Use both subjective and objective process metrics:

- original 30-dimensional pairwise process preference;
- human expert subset validation;
- ProcGuard score;
- stage coverage and stage-order violation rate;
- unsupported key-fact count per 1,000 turns;
- unverified citation rate;
- leading-question rate;
- evidence-citation coverage in prosecutor and defense arguments;
- judge intervention precision for invalid questions or unsupported claims.

### 6.4 Robustness Metrics

Robustness should be evaluated through controlled perturbations:

- counterfactual mitigation facts, e.g. compensation added/removed;
- aggravating facts added/removed, e.g. prior conviction or high alcohol level;
- noisy evidence order;
- missing evidence items;
- paraphrased evidence;
- different base LLMs;
- repeated runs with different seeds or temperatures.

Report variance, worst-case degradation, and counterfactual consistency.  A
robust model should change sentencing when legally relevant facts change and
remain stable when irrelevant wording changes.

## 7. Expected Improvements

The following are proposed targets for the next complete experiment, not claims
about already completed online TraceCourt runs:

| Metric | Current SimCourt | Target after full optimization |
|---|---:|---:|
| Term MAE | 7.087 months | below 6.5 months |
| Term within 3 months | 0.4949 | above 0.55 |
| Fine exact | 0.4100 | above 0.48 |
| Reprieve exact | 0.5000 | above 0.56 |
| Joint exact | 0.0700 | above 0.10 |
| ProcGuard average score | 46.48 | above 70 |
| Unverified law traces | 509 | reduce by at least 50% |
| Introduced key-fact traces | 114 | reduce by at least 40% |

The mechanism behind these expected gains is straightforward: the process layer
should prevent unsupported facts from entering the transcript, and the final
verified brief plus structured decision schema should prevent sentencing from
using noisy or unverified dialogue.

## 8. Ablation and Comparison Plan

Recommended ablation experiments:

1. `off` vs. `advisory` vs. `revise`: isolates runtime guard effect.
2. Verified brief only: tests whether final judgment improves without changing
   earlier dialogue.
3. Evidence ledger only: tests whether structured fact provenance improves
   process and judgment.
4. Citation verifier only: measures legal authority accuracy.
5. Numeric constraint checker only: measures sentencing calibration.
6. Memory/strategy restoration: compares simplified and structured stateful
   agents.
7. Semantic grounding vs. lexical grounding: tests whether entailment reduces
   false positives and catches paraphrased hallucinations.
8. Cross-model evaluation: repeats core settings on at least one strong API
   model and one open-source local model.

Recommended comparisons:

- SimCourt baseline;
- direct LLM judge baseline;
- PLJP;
- AgentCourt/AgentsCourt stored baselines;
- SimCourt ablations already present in `LJP_results/Ablation_Study`;
- full TraceCourt.

## 9. Code-Level Modification Directions

High-priority changes:

- `main.py`: introduce explicit court state, structured stage transitions, and
  structured final decision generation before judgment text.
- `agent.py`: re-enable low-cost structured reflection, strategy, question bank,
  and debate focus; avoid storing critical reasoning only as free-form strings.
- `simcourt_guard.py`: add evidence-ledger integration, semantic fact grounding,
  legal authority normalization, and numeric constraint checks.
- `experiments/evaluate_artifacts.py`: extend with confidence intervals,
  per-charge metrics, and regression thresholds.
- `experiments/procguard_experiment.py`: report rates per turn and per citation,
  not only absolute counts.
- `experiments/process_evaluation/LLM_eval/LLM_eval.py`: remove hard-coded API
  credentials, expose model configuration, preserve full-stage content with
  chunked evaluation, and add position-bias correction.
- `LLM/`: add retry, timeout, cost logging, deterministic decoding controls, and
  response-schema validation where the provider supports it.

Medium-priority changes:

- add unit tests for citation normalization, unsupported-fact detection, stage
  coverage, and judgment-result parsing;
- add a small fixed smoke-test case that runs without external APIs using a
  mocked LLM client;
- version prompt files and evaluation manifests;
- add documentation for reproducing the new summary artifacts.

## 10. Development Roadmap

Phase 1: evaluation reproducibility.

- Keep `experiments/evaluate_artifacts.py` as the common offline report entry.
- Add confidence intervals and per-charge breakdowns.
- Freeze a 200-case LJP split and 50-case process split.

Phase 2: structured state and final decision.

- Add evidence ledger and structured debate focus.
- Add structured final judgment schema.
- Evaluate verified-brief-only and schema-only variants.

Phase 3: stronger ProcGuard.

- Add semantic grounding and numeric legal constraints.
- Add citation authority graph.
- Evaluate `off`, `advisory`, `revise`, and full TraceCourt.

Phase 4: publication-grade validation.

- Run cross-model and robustness experiments.
- Add human expert review on a subset of trials.
- Report cost, latency, revision ratio, and failure cases.

## 11. Conclusion

The current project already has a strong multi-agent trial-generation base and
measurable advantages over several stored LJP and process baselines.  The main
technical limitation is that legal verifiability is not yet central enough to
the runtime.  The next version should treat evidence, laws, numeric facts, and
stage procedure as structured state rather than prompt text.  A full TraceCourt
implementation with evidence ledger, structured memory, semantic ProcGuard, and
validated final judgment schema is the most direct path to stronger judgment
prediction, higher trial-process quality, and better robustness.
