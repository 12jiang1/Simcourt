# TraceCourt / ProcGuard Framework Flowchart

```mermaid
flowchart TB
    %% ===== Input Layer =====
    subgraph I["Input Layer"]
        A1["Case Materials<br/>Defendant information / Indictment / Evidence"]
        A2["Law Repository<br/>resource/law.json"]
        A3["Court Procedure Schema<br/>5-stage Chinese criminal trial"]
    end

    %% ===== SimCourt Generation Layer =====
    subgraph S["SimCourt Multi-Agent Trial Generation"]
        B1["Judge Agent"]
        B2["Prosecutor Agent"]
        B3["Defense Attorney Agent"]
        B4["Defendant Agent"]
        B5["Stenographer / Record"]
        B6["Stage Controller<br/>Preparation -> Investigation -> Evidence -> Debate -> Judgment"]
    end

    %% ===== ProcGuard Layer =====
    subgraph G["TraceCourt / ProcGuard Verification Layer"]
        C1["Runtime Advisory Prompt<br/>Role-aware + Stage-aware constraints"]
        C2["Candidate Utterance Audit"]
        C3["Optional One-step Revision<br/>guard_mode = revise"]
        C4["Procedure Trace<br/>stage coverage / order / legal markers"]
        C5["Evidence Trace<br/>grounded vs introduced facts"]
        C6["Number Trace<br/>sentence / fine / amount / alcohol level"]
        C7["Law Trace<br/>normalized citation -> verified / unverified"]
        C8["Leading-question Detector<br/>court investigation legality"]
        C9["Evidence-Law Trace Graph"]
    end

    %% ===== Judgment Layer =====
    subgraph J["Proof-Carrying Judgment Layer"]
        D1["Verified Judgment Brief"]
        D2["Verified Fact Anchors"]
        D3["Verified Legal Authorities"]
        D4["Risk Warnings<br/>unsupported facts / invalid laws"]
        D5["Judge Final Decision<br/>sentence / probation / fine"]
    end

    %% ===== Output and Evaluation Layer =====
    subgraph O["Output and Evaluation"]
        E1["Generated Trial Transcript"]
        E2["Final Judgment"]
        E3["Automatic Trace Metrics<br/>citation validity / grounding / procedure"]
        E4["LJP Metrics<br/>imprisonment / probation / fine"]
        E5["Human Process Evaluation<br/>30 legal-expert aspects"]
    end

    %% ===== Main Flow =====
    A1 --> B6
    A2 --> C7
    A3 --> C4

    B6 --> B1
    B6 --> B2
    B6 --> B3
    B6 --> B4
    B1 --> B5
    B2 --> B5
    B3 --> B5
    B4 --> B5

    C1 -. "injected before response" .-> B1
    C1 -. "injected before response" .-> B2
    C1 -. "injected before response" .-> B3
    C1 -. "injected before response" .-> B4

    B5 --> C2
    C2 --> C4
    C2 --> C5
    C2 --> C6
    C2 --> C7
    C2 --> C8
    C2 --> C9
    C2 -- "risk found" --> C3
    C3 -. "rewrite request" .-> B1
    C3 -. "rewrite request" .-> B2
    C3 -. "rewrite request" .-> B3
    C3 -. "rewrite request" .-> B4

    C9 --> D1
    A1 --> D2
    C7 --> D3
    C2 --> D4
    D2 --> D1
    D3 --> D1
    D4 --> D1
    D1 --> D5

    B5 --> E1
    D5 --> E2
    C9 --> E3
    E2 --> E4
    E1 --> E5

    %% ===== Styling =====
    classDef input fill:#E8F3FF,stroke:#2F6FED,stroke-width:1px,color:#111;
    classDef sim fill:#F3EFFF,stroke:#7A4DD8,stroke-width:1px,color:#111;
    classDef guard fill:#EFFFF4,stroke:#1B8A4C,stroke-width:1px,color:#111;
    classDef judge fill:#FFF4E5,stroke:#D98200,stroke-width:1px,color:#111;
    classDef eval fill:#F7F7F7,stroke:#555,stroke-width:1px,color:#111;

    class A1,A2,A3 input;
    class B1,B2,B3,B4,B5,B6 sim;
    class C1,C2,C3,C4,C5,C6,C7,C8,C9 guard;
    class D1,D2,D3,D4,D5 judge;
    class E1,E2,E3,E4,E5 eval;
```

## How to Read the Figure

1. **SimCourt generation layer** keeps the original multi-agent courtroom simulation.
2. **ProcGuard verification layer** wraps generation with advisory prompts, utterance-level audit, optional revision, and trace construction.
3. **Evidence-law trace graph** is the key intermediate representation. It records whether procedure, facts, numbers, and legal citations are verified or risky.
4. **Verified judgment brief** is injected before final judgment, giving the judge a cleaner factual and legal basis.
5. **Evaluation** includes both standard LJP metrics and process-level legal quality metrics.

