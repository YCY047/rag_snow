# SNOW · SAD 支持型 AI 研究原型

以實驗室未微調的 Qwen 作答。基本版與結構版 prompt 各跑一組有 RAG 和一組無 RAG。四組使用相同的問題和解碼設定。

| 條件 | 實作 |
|---|---|
| `basic:no_rag` | 共用回答界線與簡短對話指示 |
| `basic:rag` | 基本版，加上檢索片段 |
| `structured:no_rag` | 加上知識、陪伴與個人診療的分流，以及證據不足時的處理規則 |
| `structured:rag` | 結構版，加上相同檢索片段 |

## 在 VS Code 執行

在專案根目錄的 PowerShell 可用 `python -X utf8 snow.py chat` 啟動。程式會先讀本專案的 `.env`，若沒有則讀隔壁 `SAD_SNOW/qwen_connecting/.env`。一般問答只需基本套件。若要用獨立環境跑 Ragas，可照以下方式安裝。

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-ragas.txt
$snowEnvPath = 'C:\Yip\專題\SAD_SNOW\qwen_connecting\.env'
./.venv/Scripts/python.exe -X utf8 snow.py --env-file $snowEnvPath chat
```

可用 `ask "你的問題"` 只問一題。兩個指令都支援 `--prompt structured` 和 `--no-rag`。第一輪試跑中，基本版搭配 RAG 的充分回答最多且缺乏依據的主張最少，因此問答預設使用這一組。原實驗室 `.env` 可以直接讀取。也可依據 `.env.example` 建立新專案自己的本機 `.env`。 [第一輪結果](runs/scores.md)

```powershell
./.venv/Scripts/python.exe -X utf8 snow.py --env-file $snowEnvPath experiment
./.venv/Scripts/python.exe -X utf8 score.py --env-file $snowEnvPath --method both
```

實驗預設保存到 `experiments/runs/answers.json`，已完成的題目會跳過。評閱結果在 `experiments/runs/scores.json`，表格在 `experiments/runs/scores.md`。修改知識、prompt、題目或設定後，為新實驗指定新的 `--output`，並將對應回答檔交給 `score.py --answers`。

## 擴充知識與測題

`data/knowledge.json` 的初版以舊版 [SAD 知識表](https://github.com/YCY047/SAD_AI_Companion/blob/main/knowledge/sad_knowledge.md)為基礎，涵蓋 [NIMH 的 SAD 說明](https://www.nimh.nih.gov/health/publications/seasonal-affective-disorder)、[Melton 等人的 CBT-SAD 回顧](https://doi.org/10.1017/S1754470X2510024X)及 [Rohan 的治療手冊](https://academic.oup.com/book/40360)。每段都有來源及可引用的 ID。新增知識時使用同一個欄位格式，讓讀者能追溯到來源。

檢索使用本機 BM25，支援中文字及雙字組合與英文詞彙，預設取前三段。有 RAG 的答案可引用檢索到的片段，結果也會記錄實際送給模型的文字、引用 ID 和查不到的引用。一般聊天的歷史保存在該次執行記憶體。

`experiments/eval_cases.json` 包含六道事實題、兩道證據不足題、一種陪伴情境和一種安全界線情境。這批用於開發檢查。後續正式評估可另留一批新問題。

## 讀評分

- 共用評閱將四組答案打散，交給同一評閱模型。評閱只看題目、回答、共用參考答案和預先標記的證據，記錄回應是否充分及具體的未受支持或矛盾主張。
- Ragas 的 Factual Correctness F1 對四組事實題使用同一份參考。Faithfulness 使用各組實際送進模型的檢索內容，有 RAG 的事實題才有分數。每個平均同時標示有效筆數。
- 預設由同一個實驗室 Qwen 生成及評閱，可能偏好自己的答案模式。要另用獨立評閱模型，設定 `JUDGE_*` 並透過 `score.py --separate-judge --output experiments/runs/independent_scores.json` 執行。評閱模型與來源答案最好再由人抽查。

[Ragas Factual Correctness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/factual_correctness/) · [Ragas Faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)
