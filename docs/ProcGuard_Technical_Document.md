# TraceCourt / ProcGuard Technical Document

## 1. Research Idea

**TraceCourt** is a proof-carrying multi-agent court simulation framework. In code it is implemented as the lightweight `ProcGuard` module so it can be plugged into the current SimCourt project without rewriting the existing agents.

The core claim is:

> A court simulation should not only generate fluent trial dialogue. It should generate a verifiable legal process in which each key utterance carries a trace to procedure, evidence, and legal authority.

This is substantially stronger than the current SimCourt design. SimCourt improves realism through five-stage procedure and role-specific agents, but generation is still mostly prompt-driven. TraceCourt adds a neuro-symbolic control layer:

- symbolic procedure state machine;
- evidence and fact trace graph;
- law citation normalization and verification;
- leading-question detector;
- runtime advisory/revision loop;
- verified judgment brief injected before final sentencing.

This makes the method suitable as a CCF-A level direction because it is not just another prompt template. It reframes legal agent simulation as **proof-carrying constrained generation** for high-stakes multi-agent systems.

## 2. Files Added or Modified

### Core Implementation

- `simcourt_guard.py`
  - `SimCourtGuard`: main verification and trace-building class.
  - `GuardFinding`: risk item, e.g. unsupported fact or invalid citation.
  - `TraceItem`: proof trace unit for facts, numbers, laws, and procedure.
  - `GuardReport`: aggregate audit report with scores and trace summary.
  - `build_verified_brief`: creates the proof-carrying judgment brief.

### Runtime Integration

- `main.py`
  - Adds `--guard_mode off|advisory|revise`.
  - Adds runtime prompt hints.
  - Adds one-step rewrite for risky utterances.
  - Injects `Verified Judgment Brief` before final judgment.

- `multirun.py`
  - Passes `--guard_mode` to `CourtSimulation`.

### Experiment

- `experiments/procguard_experiment.py`
  - Runs offline audit over existing transcripts.
  - Produces aggregate proof-trace statistics.

### Generated Outputs

- `experiments/procguard/procguard_report.json`
- `experiments/procguard/procguard_summary.md`

## 3. Architecture

### 3.1 Procedure State Machine

TraceCourt models a Chinese criminal trial as:

1. `Preparation`
2. `Court_investigation`
3. `Presentation_of_evidence`
4. `Court_debate`
5. `Defendant_statement`

The verifier checks:

- stage coverage;
- monotonic stage order;
- required procedural markers, e.g. rights notice, recusal inquiry, cross-examination, final statement.

### 3.2 Evidence-Law Trace Graph

Each transcript is converted into trace items:

| Trace kind | Example | Status |
|---|---|---|
| `procedure` | `Court_debate` | `covered` / `missing` |
| `law` | `中华人民共和国刑法第一百三十三条之一` | `verified` / `unverified` |
| `fact` | `赔偿`, `谅解`, `自首` | `grounded` / `introduced` |
| `number` | `4000元`, `2个月`, `197毫克` | `grounded` / `introduced` |

This is the key innovation. The transcript is no longer treated as plain text. It becomes a proof-carrying graph that records what the agent claims and whether the claim can be traced to the case materials, previous transcript, or law repository.

### 3.3 Legal Citation Verification

The citation verifier handles common model output variants:

- `《刑法》第133条之一`
- `刑法第133条之一`
- `中华人民共和国刑法第一百三十三条之一`
- `《最高人民法院关于适用<中华人民共和国刑事诉讼法>的解释》第一百九十三条`

It normalizes:

- short law names to full law names;
- Arabic article numbers to Chinese article numbers;
- angle-bracket variants in judicial interpretations.

Then it checks candidates against `resource/law.json`.

### 3.4 Fact Grounding

High-impact legal facts are checked against original case material and previous transcript content:

- compensation;
- victim forgiveness;
- voluntary surrender;
- confession;
- prior record;
- drunk-driving alcohol concentration;
- confession and punishment acceptance;
- administrative penalty;
- fine.

Numeric facts are also traced, because sentencing and fine numbers often affect judgment prediction.

### 3.5 Leading Question Control

During court investigation, ProcGuard detects patterns such as:

- `你是否已经...`
- `你承认...对吗`
- `事实是不是...`

This directly targets a weakness reported in SimCourt: lawful prosecutorial questioning.

### 3.6 Verified Judgment Brief

Before final judgment, `main.py` now calls:

```python
self.guard.build_verified_brief(record, case_material=self.case_data)
```

The brief contains:

- verified case fact anchors;
- verified legal authorities;
- unresolved risk items;
- sentencing constraints.

This is expected to improve legal judgment prediction because the judge agent receives a compact, verified decision substrate instead of relying only on long noisy dialogue.

## 4. Usage

Original behavior:

```bash
python main.py --guard_mode off
```

Advisory mode:

```bash
python main.py --guard_mode advisory
```

Revision mode:

```bash
python main.py --guard_mode revise
```

Offline audit:

```bash
python experiments/procguard_experiment.py
```

Optional JSON reports with verified briefs:

```bash
python experiments/procguard_experiment.py --write_briefs
```

## 5. Preliminary Results on Existing SimCourt Records

The offline audit covers 50 process-evaluation transcripts.

| Metric | Value |
|---|---:|
| Files audited | 50 |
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

The current SimCourt outputs are procedurally complete but still contain many unverifiable legal and factual claims. This strongly supports the need for proof-carrying simulation.

## 6. Expected Performance Improvements

Compared with current SimCourt, TraceCourt is designed to improve:

- **process quality**: fewer leading questions, fewer unsupported facts, better judicial legality control;
- **legal citation accuracy**: fewer fabricated or non-normalized citations;
- **judgment prediction**: the verified judgment brief reduces noisy and unsupported mitigation/aggravation facts before sentencing;
- **expert preference**: legal experts should prefer transcripts with explicit rights protection, evidence grounding, and citation accuracy;
- **auditability**: every key claim becomes machine-checkable through trace statistics.

Recommended final paper experiments:

1. SimCourt baseline.
2. SimCourt + advisory TraceCourt.
3. SimCourt + revise TraceCourt.
4. SimCourt + verified judgment brief only.
5. Full TraceCourt.

Evaluation should include LJP metrics, the original 30-aspect human process evaluation, citation accuracy, unsupported-fact rate, leading-question rate, and runtime cost.

## 7. Code Style Notes

The code is intentionally lightweight:

- no new heavy dependency;
- deterministic regex and dictionary checks;
- short dataclasses for readable reports;
- small comments before non-obvious blocks;
- default mode is `off`, so original SimCourt behavior is preserved.
