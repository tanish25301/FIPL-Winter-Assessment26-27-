---
candidate_name: "Tanish Magar"
github_repo: "https://github.com/tanish25301/FIPL-Winter-Assessment26-27-.git"
llm_models: ["none"]               
embedding_model: "none"           
retrieval: "retrieval system matches query keywords using a modified TF-IDF scoring method that accounts for document length, prioritizes relevant modules, and returns the top five results"                 
storage: ["JSON files", "Plain text files"]                  
extensions_built: []          
avg_cost_usd_per_ticket: 0.0 
p95_latency_seconds: 0.161029      
---

# Report

## 1. Summary
Built an AI-powered assistant to analyze and resolve customer support tickets. It reads each ticket's subject, description, and attachments, then searches a knowledge base of the index contains 65 sources, including historical tickets and module notes. From there, it checks if the issue is clear enough, decides whether AI can solve it, and flags technical escalations. The highlight is its predictable TF-IDF-style search that cites sources and enforces client/developer access control.

## 2. Architecture
1. Ticket T-20003 is submitted to the system reporting an issue with duplicate order numbers.
2. Our search engine checks the knowledge base and flags historical ticket T-10043 as a close match.
3. Based on that context, the system marks the ticket as clear, solvable by AI, and needing technical escalation.
4. The client gets an escalation notice along with a citation pointing to the relevant source.
5. Finally, the assigned developer can view the restricted technical fix only if they are the assigned developer.

```mermaid
flowchart TD
    A[New Support Ticket] --> B[Tokenization and Preprocessing]
    B --> C[Load Knowledge Base - 65 Sources]
    C --> D[TF-IDF Style Retrieval]
    D --> E[Top 5 Relevant Sources]
    E --> F[Ticket Analysis and Classification]
    F --> G[Solution and Citation Assembly]
    G --> H[Role Based Access Control]
    H --> I[Final Ticket Response]
 ```

## 3. How it decides
* **Solvability (R1):** The system checks in the knowledge base. If it finds enough support, it marks the ticket as AI-solvable and returns a suggested fix with citations; otherwise, it flags the ticket for human support.
* **Clarity (R2):** It inspects the ticket's subject and description. If those details are missing or vague, it classifies the ticket as unclear and prompts for more information. When enough context is present, it marks the ticket as clear and continues processing.
* **Technical Routing (R4):** The code scans the ticket text and matched historical cases. When triggered, it sets the routing decision to technical escalation so the issue reaches the engineering team rather than staying in general support.
* **Role-Based Security (R5):** After generating the response, the system checks the user's role (client vs. developer). Clients only receive the escalation notice, safe guidance, and source citations, while restricted technical fixes and internal notes are hidden. Assigned developers get full access to the technical fix and diagnostic details.       

## 4. Finding the right sources
To find relevant help across the 65 historical tickets and module notes, the system combines the new ticket's subject, description, and attachment text, then splits it into individual words (tokens). It scores every source using a TF-IDF-like keyword matching method that favors rare, specific terms over common filler words. To keep things fair, it adjusts scores for document length so longer notes don't automatically rank higher, and adds a small boost to sources from the same module. Finally, it ranks the results and pulls the top 5 matches.

This approach was chosen over simpler keyword matching like basic word counting, because counting raw matches rewards long documents and common words like "error" or "issue."

## 5. Techniques and why
| Technique | Simpler option | Why I chose it | Evidence |
| --- | --- | --- | --- |
| TF-IDF-like lexical retrieval | Basic keyword matching or raw word counting | Gives rare, specific words more weight than common filler words, keeping retrieval deterministic and free to run. | `citation_hit_rate = 1.0` across 20 practice tickets; `avg_cost_usd_per_ticket = 0.0`. |
| Document-length normalization | Unadjusted raw keyword counts | Prevents long module notes from automatically outranking shorter, more focused historical tickets just because they have more words. | `citation_hit_rate = 1.0` across 65 sources; retrieved past ticket T-10043 for T-20003. |
| Module relevance boosting | Ranking sources without module awareness | Gives a small nudge to sources from the same module so issues with similar wording stay tied to the right area of the product. | `citation_hit_rate = 1.0` and `technical_routing_f1 = 1.0` on 20 practice tickets. |
| Top-5 source retrieval | Returning only the single top match (top-1) or every matching source | Keeps context focused on the best 5 candidates out of 65, avoiding missed context from a single match and noise from returning everything. | `solvability_accuracy = 0.95` and `citation_hit_rate = 1.0` on 20 practice tickets. |
| Role-based access control | Showing the same full output to every user | Protects internal fixes by giving clients only safe escalation info while letting assigned developers see technical details. | T-20003: client and developer outputs tested separately; client did not see the restricted technical fix. |

## 6. Results

| Metric | Value on practice_tickets |
|---|---|
| solvability_accuracy |0.95|
| clarity_f1 |1.0|
| technical_routing_f1 |1.0|
| citation_hit_rate |1.0|
| avg_cost_usd_per_ticket |0.0|


## 7. Limitations and next steps

**Limitations:** Because retrieval relies on TF-IDF-like lexical matching without embeddings, it can miss relevant sources when a customer describes an issue using different wording than the 65 knowledge-base entries. Also, evaluating on only 20 practice tickets means each ticket shifts accuracy by 5%, so the high scores (0.95 solvability accuracy; 1.0 F1 and citation hit rate) may not generalize as cleanly to unseen tickets.

**With one extra week:** I would add lightweight embedding-based hybrid search to catch paraphrases, expand the test set with more edge cases to stress-test the decision thresholds, and run ablation checks to measure how much each retrieval step contributes.

**Assumptions:** Where requirements were open-ended, I assumed that five retrieved sources provide enough context without adding noise, that same-module matches deserve a slight priority boost, and that role-based filtering should default to hiding technical fixes from clients.