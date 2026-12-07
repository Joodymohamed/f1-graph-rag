# Pit Wall: a Graph-RAG Formula 1 Assistant

Milestone 3, Team 96. Pit Wall answers Formula 1 questions from the Milestone 2 Neo4j knowledge graph and explains the Milestone 1 podium model's predictions. The graph and the model supply every fact; the language model only turns those facts into sentences.

The full report is [`report/Milestone3_Report.pdf`](report/Milestone3_Report.pdf).

## Repository contents

| Part | Where |
|---|---|
| Preprocessing: intent classification and entity extraction | `src/rule_classifier.py`, `src/llm_classifier.py`, `src/intents.py`, `src/entities.py`, `src/session.py`, `src/home_map.py` |
| Cypher templates (32, parameterised) | `src/templates.py`, run through `src/graph.py` |
| Language-model layer | `src/llm_client.py`, `src/answer.py` (grounded answers), `src/explain.py` (prediction explanations) |
| Prediction module | `src/prediction.py`, with the saved Milestone 1 model in `artifacts/` |
| Pipeline and session state | `src/pipeline.py`, `src/logger.py` |
| Interface | `app.py` (Streamlit), `src/viz.py` |
| Evaluation scripts | `eval/*.py` |
| Test sets | `eval/intent_test_set.csv`, `eval/intent_holdout_set.csv`, `eval/qa_test_set.json`, `eval/explanation_cases.json` |
| Evaluation results | `eval/results/` |
| Knowledge graph build | `build_graph.py`, which runs the unchanged Milestone 2 script `ms1_2/Create_kg.py` on `dataset/` |
| Report | `report/Milestone3_Report.pdf`, `report/improvements_log.md` |

## How to run the application

1. **Install the requirements**

   ```bash
   pip install -r requirements.txt
   ```

2. **Build the knowledge graph.** Create `config.txt` in the project root with your Neo4j connection:

   ```
   URI=neo4j://localhost:7687
   USERNAME=neo4j
   PASSWORD=your_password
   ```

   Then run:

   ```bash
   python build_graph.py
   ```

3. **Set up the language models.** Create `.env` in the project root with a free Groq API key:

   ```
   GROQ_API_KEY=your_key
   ```

   For the local model, install Ollama from ollama.com and run `ollama pull llama3.2:3b`. `python check_llm.py` sends one test request to each model.

   | Model | Family | Size | Hosted |
   |---|---|---|---|
   | `openai/gpt-oss-120b` | OpenAI GPT-OSS | 120B (mixture of experts) | Groq API |
   | `qwen/qwen3.8-27b` | Alibaba Qwen | 27B | Groq API |
   | `llama3.2:3b` | Meta Llama | 3B | Locally with Ollama |

   `config.txt` and `.env` are git-ignored, so no credentials are in the repository.

4. **Start the app**

   ```bash
   streamlit run app.py
   ```

   The chat view answers questions with two chosen models side by side and shows the retrieval trace and the entity cache. The prediction view runs the podium model with a SHAP and LIME explanation.

## How the pre-race features are computed

The podium model is the saved Milestone 1 NN1, loaded with its fitted imputer and scaler from `artifacts/`. Nothing is retrained in the app, and the prediction uses the Milestone 1 threshold of 0.34.

The features follow the Milestone 1 definitions and leakage rules: every value is known after qualifying and before the race starts.

| Feature | Computed as |
|---|---|
| Starting grid position, pit-lane start flag | The published grid for the race |
| Qualifying position, reached Q2, reached Q3 | The qualifying result of the same race |
| Q1 gap to fastest | Percentage gap to the fastest Q1 lap of the same race, capped at the training 99th percentile (7.6%) |
| Grid penalty | Grid position minus qualifying position |
| Driver and constructor championship position | Standings after the previous race, never the current one |
| Driver and constructor points share | Points before the race divided by the leader's points before the race |
| Driver podium rate and average finish, last 5 starts | Over the driver's previous 5 starts, strictly before this race |
| Constructor podium rate, last 5 races | Over the constructor's previous 5 races |
| Career starts | Number of earlier starts |
| Missing-value flags | No qualifying result, no Q1 time, first round of the season (no standings), driver or constructor debut (no form history) |

Standings are not in the Milestone 2 schema, so they are not added to the graph. `artifacts/feature_lookup.csv` holds these features for every driver and race, computed from the Milestone 1 CSVs with the leakage rules above.

In the prediction view, only the values the user gives, in the chat message or the form, are filled in. Every other feature starts at its training median, shown in grey, and can be edited before pressing Predict. If only the grid or only the qualifying position is given, the other takes the same value, so the defaults never imply a grid penalty. Each field has a valid range taken from the training data, and a missing or out-of-range value is refused with a message. When the race is in the dataset, the actual finish is shown next to the prediction.

The explanation also uses pre-race facts from the graph, such as the driver's record at the circuit and the constructor's reliability, restricted to races before the scored race's date.

## The graph schema is unchanged

No label, relationship or property of the Milestone 2 schema was renamed, removed or added. `build_graph.py` runs the Milestone 2 script `ms1_2/Create_kg.py` as it is. Entity aliases such as "redbull", "mercedes amg" or "cota" live in Python (`src/entities.py`), not in the graph.

## Which questions are refused

Questions the knowledge graph cannot answer get "I don't have the knowledge to answer that…" with no retrieval:

- tyres, weather, lap times and fastest laps
- sprints, which are not in the graph
- salaries, contracts and finances
- opinions and championship predictions
- anything outside Formula 1

A refusal does not clear the entity cache. A question the graph covers but has no rows for (for example pit stops before 2011) gets "The knowledge graph has no data for that question" and is never filled from the model's own knowledge. Ambiguous or missing entities, such as "Schumacher" or "Silverstone 2020", trigger a clarifying question instead of a guess.

## Evaluation

The results in the report come from these commands. Each writes its files to `eval/results/` under its tag.

```bash
python eval/eval_intent.py --tag run1
python eval/eval_intent.py --tag run2_holdout --file intent_holdout_set.csv
python eval/eval_qa.py --tag run1
python eval/eval_qa.py --tag run2 --models llama3.2-3b
python eval/eval_qa.py --tag run2_gptfew --models gpt-oss-120b --styles few_shot --sleep 8
python eval/eval_qa.py --tag run2_gptzero --models gpt-oss-120b --styles zero_shot --sleep 8
python eval/eval_qa.py --tag run2_qwen --models qwen3.8-27b --sleep 8
python eval/eval_explanations.py --tag run1
python eval/eval_explanations.py --tag run2 --models llama3.2-3b
python eval/eval_explanations.py --tag run2_groq --models gpt-oss-120b qwen3.8-27b
python eval/qualitative_sheet.py --tag final
python eval/score_qualitative.py
```

| Script | What it does |
|---|---|
| `eval_intent.py` | Rule-based vs LLM intent classifier on the 70-question test set or the 20-question held-out set: accuracy and confusion matrices |
| `eval_qa.py` | 34 question-answering items (normal, ambiguous names, follow-ups, out of scope, empty results). Gold facts come from the correct template at evaluation time. Reports pipeline accuracy by stage, then correctness, faithfulness, out-of-scope refusal, latency and tokens for each model, zero-shot and few-shot |
| `eval_explanations.py` | 6 driver-and-race prediction cases: explanation fidelity and causal language. `--rescore` recomputes both from a saved run without calling any model |
| `qualitative_sheet.py`, `score_qualitative.py` | Print the 120-answer fluency sheet, record ratings with model names hidden, and summarise them |
