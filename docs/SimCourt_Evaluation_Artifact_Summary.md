# SimCourt Evaluation Artifact Summary

This file is generated from existing local artifacts and does not call an LLM API.

## Legal Judgment Prediction

| Method | Cases | Term MAE | Term <=3mo | Fine exact | Reprieve exact | Joint exact |
|---|---:|---:|---:|---:|---:|---:|
| Ablation/wo_court/wo_court_result | 200 | 7.061 | 0.4745 | 0.19 | 0.27 | 0.02 |
| SimCourt/from_court | 200 | 7.087 | 0.4949 | 0.41 | 0.5 | 0.07 |
| Ablation/wo_memory/from_court | 200 | 7.704 | 0.5459 | 0.425 | 0.43 | 0.07 |
| Ablation/wo_strategy/from_court | 200 | 7.821 | 0.4796 | 0.24 | 0.42 | 0.04 |
| Deepseek-V3/result_04251623 | 200 | 8.189 | 0.4388 | 0.16 | 0.21 | 0.015 |
| AgentsCourt/case_refine_result | 200 | 8.677 | 0.3641 | 0.215 | 0.495 | 0.03 |
| PLJP/result_tot | 200 | 9.195 | 0.4205 | 0.25 | 0.42 | 0.03 |
| Qwen3-8b/from_result_qwen3-8b07270032 | 199 | 10.282 | 0.4256 | 0.1658 | 0.3015 | 0.0201 |
| GPT3.5/result_gpt35_07272033 | 200 | 15.091 | 0.2843 | 0.135 | 0.17 | 0.015 |
| llama3-8b/result_llama3-8b07262223 | 200 | 16.98 | 0.2296 | 0.075 | 0.1 | 0.005 |
| GLM4-9b/result_glm4-9b12300007 | 115 | 32.288 | 0.0721 | 0.2087 | 0.4696 | 0.0087 |

## Process Preference

| Comparison | Dimensions | SimCourt | Tie | Opponent | SimCourt share |
|---|---:|---:|---:|---:|---:|
| SimCourt_vs_human | 30 | 1179 | 188 | 133 | 0.786 |
| SimCourt_vs_AgentCourt | 6 | 262 | 6 | 32 | 0.8733 |
| SimCourt_vs_AgentsCourt | 6 | 264 | 2 | 34 | 0.88 |

## ProcGuard Audit

- Files audited: 50
- Average score: 46.48
- Findings by category: {'legal_citation': 509, 'fact_grounding': 603, 'leading_question': 9}
- Trace summary: {'fact:grounded': 1193, 'number:grounded': 6590, 'law:verified': 1367, 'law:unverified': 509, 'fact:introduced': 114, 'number:introduced': 565, 'procedure:covered': 250}
