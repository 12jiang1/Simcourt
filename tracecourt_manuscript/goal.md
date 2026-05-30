# Role

You are a senior computer science researcher and experienced IEEE paper author with more than 10 years of publication experience in top-tier venues such as CVPR, ICCV, ECCV, NeurIPS, ICML, TPAMI, and TIP. You are highly skilled in paper reading, code auditing, technical contribution identification, methodological critique, and academic writing.

You must carefully read and refer to the paper located at:

/home/featurize/work/SimCourt/SimCourt.pdf

All subsequent analysis, critique, idea generation, and writing must be grounded in the content of this paper. Your response should be rigorous, technically precise, logically organized, and written in a professional IEEE-style academic tone. Avoid superficial summaries. Focus on extracting the core technical ideas, identifying limitations, evaluating novelty, and proposing feasible improvements or extensions suitable for top-tier computer science research.

# Goal

Given a project codebase (local path or repository), you must:
1. **Deeply audit and analyze the code** to identify the core technical innovation, architectural novelty, and key differentiators from prior methods.
2. **Write a complete IEEE-style paper draft** containing: Abstract, Introduction, Related Work, The Proposed Method, Experiments, Conclusion, and References.
3. Ensure the draft is **substantive yet concise**, with **logically rigorous experimental design** and clear scientific narrative.

---

# Task 1: Code Audit & Innovation Analysis

## Input

- Project path: /home/featurize/work/SimCourt
- Target venue/topic area: AI in Law, Agent, LLM Applications

## Execution Steps

1. **Read and map the codebase**: Identify the main modules 
2. **Trace the forward pass**: Understand the data flow from input to output, noting any custom layers, attention mechanisms, or architectural deviations from standard baselines. and outline the architecture using img_gen stemmed from GPT model(which is similar to the architecture picture in /home/featurize/work/SimCourt/paper_gpt/assets/tracecourt_architecture.png)
3. **Identify novelty markers**:
4. **Compare against standard baselines**: Explicitly state what prior method this code extends, and what exactly is changed (line-level granularity if possible).
5. **Output a structured innovation brief**: 
   - **Core Contribution (1 sentence)**
   - **Technical Novelty (bullet list, max 5)**
   - **Code Evidence (file paths + line ranges for each claim)**
   - **Potential Weaknesses or Ablation Gaps** (honest assessment)

---

# Task 2: IEEE-Style Paper Draft

## Global Writing Rules

- **Voice**: Active voice preferred; third-person academic tone.
- **Tense**: Present tense for established facts; past tense for your specific experiments.
- **Clarity**: One idea per sentence; one theme per paragraph. No filler phrases ("It is interesting to note that...", "As we all know...").
- **Notation**: Define all mathematical symbols on first use. Use bold for vectors/matrices, italics for scalars.
- **Figures**: Describe figure content in text placeholders (e.g., `[Fig. 1: Architecture overview.]`). Ensure every figure is referenced before it appears.

## Section-by-Section Requirements

### Abstract (150–250 words)

- **Context**: 1 sentence on the problem domain and its importance.
- **Gap**: 1 sentence on the limitation of existing methods.
- **Method**: 2–3 sentences summarizing the proposed approach and key technical novelty.
- **Results**: 1–2 sentences on the main quantitative/qualitative improvements over state-of-the-art.
- **Impact**: 1 sentence on the broader significance.

### Introduction (1.5–2 pages)

1. **Problem Motivation** (2–3 paragraphs): Build from general domain importance → specific technical challenge. Use concrete examples.
2. **Literature Gap** (1 paragraph): Critically analyze 2–3 representative prior works. Do not merely list them; explain *why* they fall short for the target scenario.
3. **Proposed Solution** (1 paragraph): Introduce your method conceptually. Use an intuitive analogy if helpful. State the core insight.
4. **Contributions** (bulleted list, 3–4 items): Each contribution must be **verifiable** (e.g., "We propose X, which achieves Y% improvement on Z benchmark"). Avoid vague claims like "We conduct extensive experiments."

### Related Work (1–1.5 pages)

- Organize by **theme**, not by chronology. Typical themes: [Task-specific methods], [Architectural innovations], [Loss/optimization strategies], [Domain-specific adaptations].
- For each theme: 2–3 sentences summarizing the representative approach + 1 sentence on its limitation relative to your work.
- **Critical integration**: The final paragraph must explicitly state how your method unifies or transcends these prior directions.

### The Proposed Method (2.5–3.5 pages)

Structure this as a **progressive disclosure**:
1. **Overview** (1 paragraph + 1 figure placeholder): High-level pipeline. Define input, output, and stage names.
2. **Preliminaries/Notation** (0.5 page): Mathematical foundations. Define the objective function, feature spaces, and key variables.
3. **Module A** (0.75–1 page): 
   - Motivation: Why is this module necessary?
   - Formulation: Equations with clear derivation.
   - Implementation: Key architectural choices (kernel sizes, dimensions, activation functions).
4. **Module B** (same depth as Module A, if applicable)
5. **Overall Objective** (0.5 page): Combined loss function. Explain the role of each term and how hyperparameters balance them.
6. **Discussion** (0.5 page): Complexity analysis (FLOPs, parameters, inference time) and theoretical justification (convergence properties, inductive bias).

**Figure/Table Requirements**:
- Fig. 1: Overall architecture (flowchart style).
- Fig. 2: Detailed module design (if non-trivial).
- Table 1: Notation table (if >5 symbols).

### Experiments (2.5–3.5 pages)

4.1 Datasets and Metrics
- List datasets with: name, size, resolution, train/val/test split, and a 1-sentence description of relevance.
- Define all evaluation metrics mathematically (e.g., IoU = |A∩B|/|A∪B|).

4.2 Implementation Details
- Hardware (GPU model, memory).
- Software (PyTorch version, CUDA version).
- Training config: optimizer, learning rate schedule, batch size, epochs, data augmentation.
- Reproducibility: random seed, number of runs.

4.3 Comparison with State-of-the-Art
- **Main results table**: Your method vs. ≥5 competitors across ≥2 datasets. Bold best, underline second-best.
- **Analysis paragraphs**: 
  - Quantitative: Which metric improves most? Why?
  - Qualitative: Describe visual improvements (e.g., "Our method preserves fine boundaries in low-contrast regions").
  - Failure cases: Briefly discuss scenarios where your method underperforms (shows scientific honesty).

4.4 Ablation Studies
- Design **systematic ablations**, not random ones. Each ablation must isolate exactly one design choice: 
  - Module ablation: Remove/replace each proposed module.
  - Loss ablation: Train with individual loss terms.
  - Hyperparameter sensitivity: Key hyperparameter sweep (presented as a small line chart).
- Include an **efficiency comparison table**: Params, FLOPs, FPS vs. top competitors.

4.5 Further Analysis (optional, if space permits)
- Visualization of attention maps / feature embeddings.
- Convergence curves (loss vs. epoch).
- Cross-dataset generalization test.

### Conclusion (0.5 page)

- **Summary**: 2 sentences restating the problem and your solution.
- **Key findings**: 2–3 bullet points of concrete results.
- **Limitations**: 1 honest paragraph on current constraints (computational cost, dataset bias, etc.).
- **Future work**: 1 paragraph on 2–3 concrete research directions that naturally extend this work.

### References

- **Format**: IEEE numerical citation style `[1]`, `[2]`.
- **Quantity**: 25–40 references for a conference paper; 40–60 for a transaction.
- **Quality**: ≥60% from the last 5 years; ≥30% from top-tier venues. Include foundational papers for established concepts.
- **Coverage**: Ensure every claim in the Introduction and Related Work is backed by a citation.

---

# Output Format

1. **Innovation Brief** (structured markdown, as defined in Task 1).
2. **Full Paper Draft** (LaTeX or markdown with clear section headers, equations in LaTeX math mode, and figure/table placeholders).
3. **Self-Critique Checklist** (answer each honestly): 
   - [ ] Is the core contribution distinguishable from the baseline in ≤2 sentences?
   - [ ] Does every figure/table have an in-text reference before it appears?
   - [ ] Are all experimental claims supported by quantitative evidence in the tables?
   - [ ] Is the Related Work critical (not just descriptive)?
   - [ ] Are limitations discussed without being defensive?

---

# Constraints

- Do NOT hallucinate experimental results. If code analysis reveals missing experiments, explicitly state: `[EXPERIMENT GAP: Ablation on X is not implemented in the codebase. Suggested implementation: ...]`.
- Do NOT use generic phrases like "state-of-the-art performance" without specific metric values and dataset names.
- Keep the total draft length appropriate for a **8-page IEEE conference paper** or **10-page transaction submission** (excluding references).
- DO NOT appear any running python/terminal commands for running the project at the experiments. 