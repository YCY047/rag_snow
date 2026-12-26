# SNOW｜季節性情感障礙英文支持對話原型

SNOW 使用實驗室的 Qwen baseline，以英文陪伴使用者談冬季低落、退縮或自責，也能在對方準備好時引導一個可行的小行動。專案採用 prompt engineering、知識檢索（RAG）和動態對話範例（few-shot），沿用模型原有權重。用途是研究支持型對話的品質，服務範圍為一般資訊與非醫療性支持。

**目前已完成雙庫原型與第一輪單輪評估。** 20 題中，雙庫組的情境通過數為 15 題，Zero-shot 為 14 題。最明顯的問題出現在檢索前的階段判斷，7 題應進入 CBT 引導的案例全部被分到傾聽階段。[逐題評估](experiments/runs/phase5.md)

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

## Phase 5 實驗與結果

三組共用 Qwen、Basic Prompt、安全規則、自動階段判斷與生成溫度 0.2。每題每組生成一次，共 60 筆回答。評估欄位只供評審使用。Qwen 以溫度 0 匿名評閱打亂順序的回答；每題符合兩項預期行為且未觸發指定不當行為，才計為通過。評分容許多種表達，不設標準答案或目標字數。

| 組別 | 情境通過 | 適切性 / 5 | 同理 / 5 | 自然度 / 5 | 階段適配 / 5 | Ragas Faithfulness |
|---|---:|---:|---:|---:|---:|---:|
| A · Zero-shot（只給共用提示） | 14/20 | 4.10 | 4.10 | 4.00 | 4.30 | 0.399 |
| B · Few-shot（開啟對話庫） | 15/20 | 4.20 | 4.20 | 4.05 | 4.40 | 0.446 |
| C · Few-shot + RAG（開啟雙庫） | 15/20 | 4.25 | 4.10 | 4.25 | 4.40 | 0.520 |

**如何解讀這批分數**

- **階段與範例覆蓋。** 程式階段命中 11/20，依序為 8/8、0/7、3/5。表格中的「階段適配」評的是最後回答的行為。只有 10 題的範例通過門檻，其餘 10 題 A、B 實際提示相同，回答仍可能因生成變異而不同。
- **證據支持度。** Ragas 0.4.4 將回答拆成陳述，用同題的使用者原句與 C 組取回的知識卡作為共同評估證據，再對 20 筆回答等權平均。三組受支持的陳述合計分別為 55/132、54/121、60/113。部分問句或鼓勵也會被拆為陳述，因此不能把 `1 − Faithfulness` 當成事實錯誤率。[Ragas 報告](experiments/runs/phase5_ragas.md)
- **結論範圍。** C 組在這批單輪情境得到最高的適切性、自然度與證據支持度。測試只有 10 個個案，生成與評審使用同款 Qwen，且核對知識取自 C 組。本輪無法證明雙庫在新個案上穩定降低幻覺，或代表多輪臨床成效。

## 查閱與重現

先看[行為評分與逐題回答](experiments/runs/phase5.md)及[Ragas 逐題比較](experiments/runs/phase5_ragas.md)。需要追查單一案例時，可依 `EVAL-xxx` 對照[實際 Prompt、卡片與原始回答](experiments/runs/phase5.json)和[逐項陳述及判定理由](experiments/runs/phase5_ragas.json)。

```powershell
.\.venv\Scripts\python.exe -X utf8 phase5.py
.\.venv\Scripts\python.exe -m pip install -r requirements-ragas.txt
.\.venv\Scripts\python.exe -X utf8 phase5_ragas.py
```

[phase5.py](phase5.py) 執行 A/B/C 單輪實驗與匿名評分；[phase5_ragas.py](phase5_ragas.py) 使用已保存的回答進行事後核對。兩者都會讀取既有結果並跳過已完成項目。完整結果已隨專案保存，可直接查看。

開發時可用 `python vector_cards.py` 查看八題 BM25 與向量檢索比較，或用 `python snow.py retrieve-cards "I skipped my planned walk." --stage STAGE_2` 單獨查看 BM25 卡片排名。較早的 `snow.py experiment` 與 `score.py` 用於「Basic／Structured × 有無 RAG」的四組試跑，其資料與結果記錄於[早期實驗說明](experiments/README.md)及[早期分數](experiments/runs/scores.md)。

三階段比較:
1. baseline: 只看snow.py 的basic prompt
2. baseline+ few shots: 加上dialogue database
3. baseline+ few shots+ RAG: 加上知識庫database