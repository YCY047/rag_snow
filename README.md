# SNOW｜季節性情感障礙英文支持對話原型

SNOW 使用實驗室的 Qwen baseline，以英文陪伴使用者談冬季低落、退縮或自責，也能在對方準備好時引導一個可行的小行動。專案採用 prompt engineering、知識檢索（RAG）和動態對話範例（few-shot），沿用模型原有權重。用途是研究支持型對話的品質，服務範圍為一般資訊與非醫療性支持。

**目前進度**　雙庫原型已完成。團隊用 10 個保留個案建立 20 個英文單輪情境，固定同一批 60 則 Qwen 回答，先做 Phase 5 行為評分，再從檢索品質、幻覺與回覆關聯性、CBT 對話技巧三個角度重新評估。加入知識庫後，被標記有幻覺的回答從 2/20 降至 1/20，但 7 題應進入 CBT 引導的情境全部停在傾聽階段，本輪未測到 CBT 技巧卡的效果。[三種評估的逐題對照](scoring/comparison.md)

## 在本機啟動

從專案根目錄開啟 PowerShell。新環境先建立虛擬環境並安裝套件；已有專案 `.venv` 的隊友可直接使用下方聊天指令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

在專案根目錄建立本機 `.env`，將以下佔位文字換成實驗室提供的值。API key 只放在自己的環境。首次向量檢索會下載 MiniLM 到使用者快取，生成回答時需要能連到實驗室端點。

```dotenv
QWEN_BASE_URL=<lab-base-url>
QWEN_API_KEY=<lab-api-key>
QWEN_MODEL=<lab-model-id>
```

```powershell
.\.venv\Scripts\python.exe -X utf8 snow.py ask "I keep turning down invitations and then I feel guilty."
.\.venv\Scripts\python.exe -X utf8 snow.py chat
```

`ask` 執行一輪；`chat` 保留當次對話的前文和暫停狀態，輸入 `quit` 結束。兩者預設使用英文 Basic Prompt 和雙庫。常用選項有 `--no-few-shot`（只保留知識庫）、`--no-rag`（關閉雙庫）、`--retriever bm25`（知識卡改用詞彙檢索）、`--stage STAGE_2`（固定階段）和 `--prompt structured`。

## 一則訊息如何變成回答

1. **判斷當輪需求。** 程式根據英文線索、前一輪階段與暫停狀態決定 Stage。STAGE_1 傾聽、探索或提供衛教；STAGE_2 在使用者願意時引導 CBT 或微行動；STAGE_3 確認具體承諾、回顧或收尾。使用者表達只想被傾聽時，系統可以暫停介入。[階段與選卡規則](cards.py)
2. **搜尋兩個獨立索引。** 預設用本機 `all-MiniLM-L6-v2` 將文字轉成 384 維向量，透過餘弦相似度排序。索引建在記憶體，同一個聊天工作階段可重複使用。[向量檢索實作](vector_cards.py)
3. **組合 XML Prompt。** 放入角色、安全規則、階段、回答風格、選中的知識卡和範例。知識卡提供內容依據；對話範例示範如何接住情緒或支持行動，個人細節應取自當前使用者的發言。
4. **交給 Qwen 生成。** 單輪送出當前訊息，多輪另外帶入這次聊天的歷史。模型以英文自由回覆，是否提問取決於當下需求。[對話入口](snow.py)

| 資料來源 | 內容與檢索方式 |
|---|---|
| [知識卡](data/cards/) | 10 張 SAD、12 張 CBT、5 張對話引導卡。先考慮階段和技巧觸發條件，預設每輪最多取 3 張。暫停或行動承諾時使用對應引導卡。 |
| [對話範例](dialogue_cards.json) | 150 筆去識別化英文單輪對話，三階段各有 60、60、30 筆。只將使用者的 `embedding_key` 向量化，同階段且相似度達 0.46 才取用，最多 2 筆。選中後才把對應的 `ideal_response` 一起放入提示。 |

原始資料共有 50 個模擬個案、395 份已篩選劇本。沿用 seed 42 按個案切分，40 個個案的 317 份劇本供挑選範例，另外 10 個個案的 78 份劇本供評估。建卡與出題使用劇本對話，排除患者背景。150 筆示例各來自不同劇本；評估集則每個保留個案取兩題。[20 組英文情境](experiments/phase5_scenarios.json)

## 實驗怎麼比較

每個保留個案提供兩個獨立情境。每題只送出一則使用者訊息，三組各回覆一次，共 60 則。三組共用實驗室 Qwen、Basic 回覆風格、角色與安全規則、階段判斷，以及生成溫度 0.2。預期行為只提供給評審。範例或卡片是否實際進入提示，可逐題核對。[測試情境](experiments/phase5_scenarios.json) · [實際提示、卡片與回答](experiments/runs/phase5.json)

| 組別 | 共用提示 | 對話範例庫 | 知識卡庫 |
|---|:---:|:---:|:---:|
| A · Zero-shot | ✓ | — | — |
| B · Few-shot | ✓ | ✓ | — |
| C · Few-shot + RAG | ✓ | ✓ | ✓ |

## 新版評估與結果

三套評分流程讀取同一份已保存的回答，各自衡量不同問題。以下為專案已提交的結果。

| 方法 | 對象 | 評估問題 |
|---|---|---|
| [Ragas 檢索評估](scoring/rater_1/results/report.md) | C 組，20 則 | Qwen 評估卡片是否相關、有用的卡片是否排在前面、回答的陳述是否有證據支持。三項平均依序為 **0.287、0.604、0.471**（0–1）。 |
| [LLM 盲評](scoring/rater_2/results/report.md) | A/B/C，60 則 | Claude 在隱藏組別後，依使用者原句與同題 C 組知識卡，標記捏造個人細節、無依據事實或與證據矛盾的句子，並評回答關聯性。 |
| [CTRS+SAD 盲評](scoring/rater_3/results/report.md) | A/B/C，60 則 | 同款 Claude 另行評估理解、人際效能、合作、引導式發現、聚焦關鍵與改變策略，每項 0–6 分。[量表與評分準則](scoring/rater_3/ctrs_sad.md) |

| 每組 20 則回答 | A · Zero-shot | B · Few-shot | C · Few-shot + RAG |
|---|---:|---:|---:|
| 至少一句被標記為幻覺 | 3/20 | 2/20 | 1/20 |
| 平均關聯性（滿分 5） | 4.45 | 4.40 | 4.65 |
| 平均 CTRS+SAD 總分（滿分 36） | 19.40 | 18.70 | 19.45 |

**幻覺少在哪裡？** B、C 逐題配對後，C 在 EVAL-018 少一則錯誤，沒有新增；EVAL-020 兩組都把「差點錯過電話」說成已經逃避。三組合計六則被標記，五則與使用者敘述矛盾，一則捏造個人細節。這批資料支持的結論限於少量情境轉述錯誤，對醫療知識幻覺的影響仍待驗證。[逐題判定](scoring/rater_2/results/report.md)

**哪個環節最需要改？** 階段判斷命中 11/20，三階段依序為 8/8、0/7、3/5；12 張 CBT 技巧卡在這批回答中一次也沒有被取回。另有 10 題未取到對話範例，A、B 的實際提示相同。改善階段規則時應使用開發側的 40 個個案，保留這 20 題作比較。[綜合分析](scoring/comparison.md)

**解讀限制。** 每題每組只生成一次；兩套 Claude 盲評使用同一模型，尚無人工評分核對。CTRS+SAD 是針對本專案改寫的單輪量表，仍待驗證。這些結果不足以推論多輪表現或臨床成效。

## 與第一輪 Phase 5 評分的關係

第一輪由 Qwen 匿名評估同題三則回覆，依兩項預期行為與指定不當行為判定情境是否通過，另評適切性、同理、自然度和階段適配。通過數為 **A 14/20、B 15/20、C 15/20**。第一輪另以同題使用者原句與 C 組知識卡作共同證據，三組 Ragas Faithfulness 分別為 **0.399、0.446、0.520**。新版 Ragas 的 **0.471** 是另一次只評 C 組的結果。兩次評分應分開報告；忠實度也不能直接換算成幻覺率。[第一輪行為評分](experiments/runs/phase5.md) · [第一輪 Ragas](experiments/runs/phase5_ragas.md)

## 如何重現與接手

從專案根目錄執行。只想看結果可直接開啟上述報告。Phase 5 腳本會沿用既有進度；新版評分的預設輸入是 `experiments/runs/phase5.json`，可以直接重評已保存的回答。

```powershell
.\.venv\Scripts\python.exe -X utf8 phase5.py
.\.venv\Scripts\python.exe -m pip install -r requirements-ragas.txt
.\.venv\Scripts\python.exe -X utf8 phase5_ragas.py
.\.venv\Scripts\python.exe -X utf8 scoring/rater_1/ragas_score.py
```

要透過 API 執行後兩套盲評，在本機 `.env` 另設 `JUDGE_BASE_URL`、`JUDGE_API_KEY`、`JUDGE_MODEL`，指向 OpenAI 相容的評審端點。要保留已提交報告，請以 `--output` 指定新的結果目錄。兩支程式也支援 `--export-blind` 匯出匿名題目及 `--import-ratings` 匯回外部評分，詳見各自的 `--help`。

```powershell
.\.venv\Scripts\python.exe -X utf8 scoring/rater_2/llm_judge.py --output experiments/runs/review_llm
.\.venv\Scripts\python.exe -X utf8 scoring/rater_3/ctrs_score.py --output experiments/runs/review_ctrs
```

調整回答風格從 [snow.py](snow.py) 開始，調整階段與 XML 提示看 [cards.py](cards.py)，調整向量檢索看 [vector_cards.py](vector_cards.py)。早期 Basic／Structured 與有無 RAG 的四組試跑另見[早期實驗說明](experiments/README.md)。
