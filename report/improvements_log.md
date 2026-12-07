# Improvements log (issues found in manual testing and how they were fixed)

| # | Issue observed | Stage | Fix |
|---|---|---|---|
| 1 | Grand Prix answers showed "API connection error": the configured Groq model names had been retired (HTTP 404 model_not_found) | LLM layer | Listed the models available to the key, switched to gpt-oss-120b and qwen3.8-27b on Groq plus llama3.2:3b hosted locally with Ollama; added `check_llm.py` |
| 2 | Reasoning models (gpt-oss) could spend the whole token budget thinking and return an empty answer | LLM layer | Low reasoning effort and a 1,024-token floor for reasoning models; empty completions raise an error and fall back to the rows |
| 3 | Few-shot examples used invented numbers (Alonso at Monaco: 6 podiums, real value 5) | LLM layer | Regenerated all few-shot rows from the real graph with `fewshot_rows.py` and rewrote the example answers to quote them exactly |
| 4 | Prediction: grid given in the message but qualifying left at its default (11) created a fake 8-place "penalty" gain, which became the largest SHAP contribution | Prediction input | If only grid or only qualifying is given, the other defaults to the same position (no penalty assumed) and Q2/Q3 follow from it |
| 5 | Prediction explanation stated default placeholders as facts ("McLaren's 6th-place standing") | Explanation prompt | Contributions built from defaults are labelled as placeholders in the prompt and the task forbids describing them as real |
| 6 | "Who won in Monaco in 1999?" was routed by the rule classifier to driver_performance and asked "Which driver?"; the reply "the driver who won..." matched the surname of Paddy Driver | Intent + entity | Rule patterns for "who won"/"winner" with a circuit or race and no driver go to race_circuit_facts; common words (driver, won, know, ...) can no longer match surnames |
| 7 | With the LLM classifier the same question reached race_circuit_facts but the circuit_races template, which has no winner column; llama3.2-3b then named a winner that was not in the rows (hallucination) | Query selection + model | "who won / winner / podium" inside race_circuit_facts selects race_result, resolving the race from circuit + year |
| 8 | "Where does he live?" after a driver question was treated as a follow-up and answered with statistics | Session / intent | Pronoun follow-ups only skip the classifier when the message also contains an intent keyword; personal-life questions are out-of-scope patterns |
| 9 | "How many pit stops did Verstappen make?" asked for a race instead of a season | Query selection | A driver without a race goes to the driver season pit-stop template, which asks for the season |
| 10 | "Did any British drivers race at home at Silverstone 2023?" used the overall home-vs-away template | Query selection | A circuit plus a year counts as a race for race-level templates (home drivers, race result) |
| 11 | Qwen read First_Season of a ranged career query as the driver's first season ("his first and only season") | LLM scope | The scope line now states that first and last seasons are inside the requested range |

## Evaluation fixes found while reading the first results (run 1)

| # | Issue | Fix |
|---|---|---|
| E1 | 22 of the LLM classifier's 24 "errors" were Groq rate-limit responses (HTTP 429, 30 requests/minute), not wrong labels | The LLM client waits for the time Groq asks for and retries up to 4 times; the intent evaluation spaces requests 2.1 s apart |
| E2 | Faithfulness flagged years from the Data scope line (1950, 2011, ...) and pieces of race times (1:44:31.275) as invented numbers | The scope line is part of the context the answer is checked against, and times are split the same way in context and answer |
| E3 | Faithfulness flagged "Sergio Pérez" and "Kimi Räikkönen" as invented names because the context was JSON-escaped (Pérez) | Context is serialised with ensure_ascii=False |
| E4 | Correctness missed number words ("reached Q3 once") | Number words (once, twice, one ... twenty) count as numbers |
| E5 | The causal-language flag fired on negations ("these do not guarantee a podium") | The flag ignores causal terms negated in the same clause |

## Run 2 improvements (chosen from the run-1 numbers)

| # | Weak point in run 1 | Change for run 2 |
|---|---|---|
| R1 | Zero-shot faithfulness 0.85 (gpt-oss, Qwen) and 0.93 (llama): answers described the scope as "1950 to 2024" for single-season questions (e.g. "Albon's Q3 appearances in 2022 ... from 1950 through 2024"), copying the dataset range from the persona instead of the scope of the figures | Task rule 5 now asks for the scope of these specific figures (season, period, race or circuit from the entities, plus the exclusions in the Data scope line) and forbids "1950-2024" unless every season is covered |
| R2 | Rule-based classifier 87.1% (61/70): misses on paraphrases with no matching pattern ("took victory", "who were the drivers for", "what city", "climbed the most positions", "local drivers", "side by side", "who scored more ... or ...", "how X did at") | Added general patterns for these phrasings and a two-driver comparison rule. Because these patterns were written after seeing test-set errors, the classifier is also scored on a new 20-question held-out set (`intent_holdout_set.csv`) written afterwards |
| R3 | The LLM classifier answered "unsure" for "How many points did he score in 2019?" after a Verstappen question (the only pipeline miss) | The classifier prompt states that pronouns refer to the previous turn's subject and the message should be classified by what it asks |
| R4 | 3 of 6 gpt-oss explanations fell back to the plain-text explanation | Explanation token budget raised to 900 and the error detail is now saved; requests are spaced 2.5 s apart |
| R5 | "predict max at abu dhabi grand prix in 2025" was refused as out of scope: the LLM classifier's prompt says the graph covers 1950-2024, so it treated a 2025 race as outside the data ("Predict Norris at the 2025 British Grand Prix" was routed correctly) | The prompt states that prediction requests are in scope for any season, and an explicit "predict"/"forecast" request naming a driver goes to podium_prediction even if the LLM says out_of_scope; championship predictions stay out of scope |
| R6 | The LLM classifier answered "unsure" for the "he" follow-up (Q26) again in one run even with the pronoun rule, so the pipeline asked the user to rephrase | When the LLM is unsure, the rule classifier decides if it finds a matching intent; the user is asked to rephrase only when neither classifier has an answer |
| E6 | Explanation fidelity missed features named with Unicode hyphens ("pole‑position start") or with a word in between ("team's low points share") | Text is normalised before matching and the grid and constructor-share keywords cover these phrasings; "rather than any single cause" is no longer flagged as causal. Existing results are rescored offline with `--rescore` |
| E7 | Evaluation scripts kept running when api.groq.com could not be reached, filling results with fallback rows | Scripts stop with a clear message on connection errors |
