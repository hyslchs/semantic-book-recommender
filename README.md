# Semantic Book Recommender

這是一套可自行匯入書目資料的語意書籍推薦系統。它使用 OpenAI embedding 將書名、作者、內容簡介與主題詞轉成向量，保存到本機 LanceDB，並提供：

- 自然語言語意搜尋
- 以一本書尋找相似書籍
- 隨機書目探索
- FastAPI REST API 與互動式 API 文件
- 免額外前端建置的繁體中文網頁介面

這個公開版本刻意不包含任何原始書目資料、向量資料庫、問卷結果、參與者資料、評估系統、管理後台或 `.env`。下載後必須匯入自己的書目資料才能使用。

## 系統需求

- Python 3.10 以上
- OpenAI API key
- 可讀取的 CSV、JSONL 或 Parquet 書目檔案

向量化會呼叫 OpenAI API並產生費用。建議先用少量資料測試欄位與預估成本，再處理完整館藏。

## 快速開始

### 1. 安裝

```bash
git clone https://github.com/hyslchs/semantic-book-recommender.git
cd semantic-book-recommender
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
```

Windows PowerShell 啟用虛擬環境的指令為：

```powershell
.venv\Scripts\Activate.ps1
```

### 2. 設定環境變數

```bash
cp .env.example .env
```

編輯本機的 `.env`，至少填入：

```dotenv
OPENAI_API_KEY=你的金鑰
```

`.env` 已由 `.gitignore` 排除。請勿把真實金鑰寫進 `.env.example`、程式碼、issue 或 commit。

### 3. 準備書目

最簡單的方式是依照 [examples/catalog-template.csv](examples/catalog-template.csv) 準備 UTF-8 CSV。只有 `title` 是必要欄位：

| 欄位 | 必要 | 用途 |
|---|---:|---|
| `id` | 否 | 原系統中的唯一識別碼；未提供時會自動產生穩定 ID |
| `isbn` | 否 | 去重與顯示 |
| `title` | 是 | 書名與 embedding 文字 |
| `author` | 否 | 作者與 embedding 文字 |
| `year` | 否 | 出版年 |
| `description` | 否 | 內容簡介與 embedding 文字 |
| `subjects` | 否 | 主題詞與 embedding 文字 |
| `location` | 否 | 館藏地 |
| `call_number` | 否 | 索書號 |
| `text` | 否 | 若提供，會直接作為 embedding 文字並取代自動組合內容 |

若原始欄名不同，可建立 JSON 欄位對照。格式可參考 [examples/column-map.example.json](examples/column-map.example.json)：

```bash
bookrec-ingest \
  --input /path/to/your/catalog.csv \
  --column-map examples/column-map.example.json
```

欄位對照方向是「原始欄名」到「本系統標準欄名」。

### 4. 建立向量資料庫

標準欄位的 CSV 可以直接匯入：

```bash
bookrec-ingest --input /path/to/your/catalog.csv
```

預設行為：

- 模型：`text-embedding-3-large`
- 維度：768
- 資料庫：`storage/lancedb`
- 資料表：`books`
- 1,000 筆以上自動建立 cosine IVF-PQ 索引；較小資料集使用 flat search
- 已存在同名資料表時停止，不會無提示覆寫

需要重建時必須明確指定：

```bash
bookrec-ingest --input /path/to/your/catalog.csv --mode overwrite
```

需要接續加入資料時：

```bash
bookrec-ingest --input /path/to/more-books.csv --mode append
```

`append` 資料必須使用相同 embedding 模型與維度。若變更模型或 `BOOKREC_EMBEDDING_DIMENSIONS`，請以 `--mode overwrite` 重建整張表。

### 5. 啟動系統

```bash
bookrec-api --host 127.0.0.1 --port 8000
```

開啟：

- 網頁介面：<http://127.0.0.1:8000>
- API 文件：<http://127.0.0.1:8000/docs>
- 健康檢查：<http://127.0.0.1:8000/api/health>

## API

| Method | 路徑 | 說明 |
|---|---|---|
| `GET` | `/api/health` | 確認書目資料庫是否已載入 |
| `GET` | `/api/config` | 查看 embedding 模型與維度 |
| `GET` | `/api/search?q=...&limit=12` | 自然語言語意搜尋 |
| `GET` | `/api/books/random?limit=12` | 隨機取得書目 |
| `GET` | `/api/books/{id}` | 取得單筆書目 |
| `GET` | `/api/books/{id}/recommendations?limit=12` | 取得相似書推薦 |

範例：

```bash
curl --get http://127.0.0.1:8000/api/search \
  --data-urlencode "q=台灣自然生態入門" \
  --data-urlencode "limit=5"
```

## 設定

所有執行期設定都透過環境變數提供：

| 變數 | 預設值 | 說明 |
|---|---|---|
| `OPENAI_API_KEY` | 無 | OpenAI API key |
| `BOOKREC_EMBEDDING_MODEL` | `text-embedding-3-large` | embedding 模型 |
| `BOOKREC_EMBEDDING_DIMENSIONS` | `768` | 向量維度 |
| `BOOKREC_DB_URI` | `storage/lancedb` | LanceDB 路徑 |
| `BOOKREC_TABLE_NAME` | `books` | 資料表名稱 |
| `BOOKREC_CANDIDATE_MULTIPLIER` | `25` | 去重前的候選擴張倍數 |
| `BOOKREC_NPROBES` | `20` | IVF 搜尋探測分區數 |
| `BOOKREC_REFINE_FACTOR` | `10` | ANN 候選精煉倍數 |
| `BOOKREC_CORS_ORIGINS` | `http://localhost:8000` | 逗號分隔的前端來源 |

建庫與查詢的模型、維度必須一致，否則查詢會失敗或結果無法比較。

## 推薦流程

1. 匯入工具清理欄位，跳過沒有書名的資料。
2. 若沒有 `text`，以書名、作者、內容簡介與主題詞組合 embedding 文字。
3. 批次呼叫 OpenAI Embeddings API。
4. 將書目中繼資料與 768 維向量寫入 LanceDB。
5. 查詢時先取回較多向量候選，再依 ID、ISBN 與正規化書名去重。
6. 書對書推薦會另外排除種子書本身。

## 資料與隱私邊界

公開 repo 應只包含程式碼、說明文件與空白欄位範本。以下內容不應 commit：

- 真實書目 CSV、JSONL、Parquet 或 embeddings
- `storage/`、`db/`、LanceDB 資料
- `.env`、API key、私鑰或部署密碼
- 問卷、評估、受試者、回饋與行為追蹤資料
- SQLite／Excel 匯出檔與管理後台資料

提交前可執行：

```bash
python scripts/check_public_repo.py
```

此檢查是最後一道基本防線，仍應在 `git status` 與 `git diff --cached` 中人工確認預計上傳的檔案。

## 開發與測試

```bash
pip install -e ".[dev]"
ruff check .
pytest -q
python scripts/check_public_repo.py
```

## 部署提醒

`bookrec-api --host 0.0.0.0` 可讓同網路或容器外部連線，但正式公開服務前仍應加上 HTTPS、反向代理、速率限制與適當的存取控制。請勿將 `.env` 或 LanceDB 目錄放進網站可下載路徑。

## 授權

本專案採用 [MIT License](LICENSE)。匯入的書目資料仍受其原始資料來源、授權條款與個資規範約束，MIT License 不會改變資料本身的權利狀態。
