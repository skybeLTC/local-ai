# local-ai

這個 repository 是本機 AI / OpenCode 環境的公開管理層。它保存可跨機器共用、可公開的設定與文件；OpenCode source fork 與 machine-specific private config 各自使用獨立 Git repository。

## Documentation convention

這個 repository 的 `README.md` 與 `AGENTS.md` 都是 AI-facing context，但責任不同，不以「human vs AI」區分。

- `README.md` 是 AI-friendly、human-readable 的 documentation/context owner。由這個 repository 追蹤的 README prose 預設使用臺灣繁體中文；technical identifiers、paths、commands、code 與必要 technical terms 保留原樣。
- `AGENTS.md` 是 agent execution policy。由這個 repository 追蹤的 AGENTS 預設使用英文，只保存執行時需要的 invariant、safety boundary、MUST / MUST NOT behavior 與精確 navigation。
- 同一個 scope 可以同時有 README 與 AGENTS。Mandatory execution rule 的 minimum actionable form 必須存在 `AGENTS.md`；README 負責 deeper rationale、architecture、lifecycle 與 maintenance context。
- 語言是這個 repository 的 writing convention，不決定 authority，也不改變 runtime-loading semantics。獨立 Git repository 仍遵循各自的 documentation / agent policy。

## Repository map

```text
~/local-ai/
├── README.md
├── AGENTS.md
├── bin/
│   └── opencodeTools
├── tools/
│   └── opencode/
│       ├── opencode-sessions
│       ├── opencode-export-session
│       ├── test_cli.py
│       └── test_export_metadata.py
├── config/
│   └── opencode/
│       ├── README.md
│       ├── AGENTS.md
│       ├── opencode.jsonc
│       ├── prompts/
│       └── skills/                    # present as skills are adopted
├── opencode-satellites/
│   └── README.md               # satellite layout invariant; child dirs are independent repositories
├── opencode/                   # independent OpenCode source repository
└── private/                    # independent private configuration repository
```

Root Git 以 `.gitignore` 排除 `/opencode/`、`/private/` 與 `/opencode-satellites/` 下除 `README.md` 以外的所有內容。這些目錄不是 root repository 的 vendored content，也不應被 root commit 吸收。

## Responsibility map

- `config/opencode/`：公開、provider-neutral 的 OpenCode shared configuration。架構與維護入口由 `config/opencode/README.md` 負責。
- `config/opencode/AGENTS.md`：所有 OpenCode primary/subagent 都需要的 global runtime rules。
- `config/opencode/prompts/`：各 agent 的 role-specific runtime contract。
- `config/opencode/skills/` (存在時)：可公開的 OpenCode skills；每個 skill 由自己的 `SKILL.md` 與 supporting documentation 負責。
- `opencode-satellites/`：OpenCode 周邊工具的 source checkout 集合。Root repository 只擁有 `opencode-satellites/README.md` 描述的 layout invariant 與 ignore rule；每個子目錄都是獨立 Git repository，其 branch、build、release 與 publication policy 由該 repository 自己負責。
- `opencode/`：OpenCode source/release maintenance repository。Source fork 的 branch、build、release 與 publication policy 不由這個 root repository 管理。
- `private/`：machine-specific provider/model profile 與其他不公開設定。Public repository 只描述它的 interface，不記錄實際 private mapping。

## Public OpenCode helpers

`bin/opencodeTools` 是公開的 CLI 入口。`sessions`、`export-session` 和 `help` 都能在沒有 private repository 的環境使用。子命令前不加 `--`。

說明分三層。查看說明不會查詢或匯出 session。

| 想查的內容 | 用法 | 等效寫法 |
| --- | --- | --- |
| 目前可用的指令與常用參數 | `opencodeTools help` | `opencodeTools --help` |
| 一個指令的完整參數 | `opencodeTools help sessions` | `opencodeTools sessions --help` |
| 一個選項的限制、預設行為與範例 | `opencodeTools help sessions -n` | `opencodeTools sessions -n --help` |

`-h` 和 `--help` 等效。選項也可以放在 `--help` 後面，例如 `opencodeTools sessions --help --max-count`。查詢時只填一個選項名稱，保留前面的短橫線，不必填值。要了解原始匯出模式，請用 `opencodeTools help export-session --no-filter`。

如果同層另有 `private/bin/opencodeTools-private`，且目前的 `OPENCODE_CONFIG` 指向該 private checkout 的 work profile，dispatcher 才載入 private 擴充指令。擴充程式本身負責辨識環境；public 不保存 work 專屬指令清單或內部設定。

`opencodeTools sessions` 跨專案列出最近更新的 **32 筆**未封存頂層 session，依更新時間由新到舊排序，按終端機顯示寬度對齊。工具會將筆數上限直接傳給 V2 fork 的 `opencode session list --global --format json`。

- `opencodeTools sessions -n 20` 或 `opencodeTools sessions --max-count 20` 最多列出 20 筆。
- `opencodeTools sessions --all` 逐頁取得全部符合條件的 session，不能與 `-n` 或 `--max-count` 併用。原本依賴完整清單的腳本請加上 `--all`。

### 匯出 session

**兩種模式都會覆蓋目前目錄的同名檔案。** 將 `SESSION_ID` 換成列表中的實際 ID。工具呼叫原生 `opencode session export`，只匯出指定 session 已寫入的對話紀錄，不會遞迴匯出子 session，也不直接查詢 SQLite。

| 用途 | 指令 | JSON 內容 |
| --- | --- | --- |
| 閱讀與分析 | `opencodeTools export-session SESSION_ID` | 預設過濾並重新序列化，保留欄位順序與陣列順序，不保證原始縮排或可重新匯入 |
| 備份或 `opencode session import` | `opencodeTools export-session SESSION_ID --no-filter` | 逐位元組保留 OpenCode 原始 JSON |

兩種模式都產生 `SESSION_ID.json` 與 `SESSION_ID.json.zst`，權限為 `0600`。工具在私有暫存目錄驗證 JSON，以 `zstd -19 -T0 -v --rsyncable` 壓縮並檢查壓縮檔，然後逐一替換兩個輸出檔。兩檔無法同時原子替換。執行時需要 `opencode`、`python3` 和 `zstd`。

預設匯出成功後，最後一行依序顯示原始 JSON、過濾後 JSON 與壓縮檔的實際大小。原始大小取自本次 OpenCode 匯出的暫存檔。`>` 表示處理順序，小檔案可能因縮排或壓縮格式而變大。`--no-filter` 不顯示這行摘要。

兩種模式都不遮蔽敏感資料。訊息、工具輸出、附件與檔案 URL 可能含有機密資訊、本機路徑或完整圖片，加入 Git 或分享前請先檢查。

#### 預設過濾規則

只刪除指定欄位，不改寫內容、不合併重複的 skill 呼叫、不新增引用。保留所有訊息與內容片段，包括文字為空的 reasoning。保留原生 ID、引用、時間、模型、用量、錯誤、附件和未知欄位。只有因過濾而變空的選用物件才會一併移除，其餘層級不變。

- 在 assistant 的 reasoning 片段中，移除 `native` 內已知的密文與簽章字串。包括直接存放及位於 `openai` 下的 `reasoningEncryptedContent`，以及直接存放及位於 `anthropic` 下的 `signature`、`redactedData`。
- 在已完成的 compaction 中，只處理 `native.messages` 內 assistant 的 reasoning 和 compaction 片段。移除 `encrypted` 字串及 reasoning 的 `providerMetadata` 內上述已知 Provider 的密文與簽章，保留摘要、識別資訊與整個訊息序列。

工具欄位僅在同一次呼叫已完成、結果只有一個文字片段，且能從保留資料完整還原該欄位時移除。下表的欄位路徑以 `state.metadata` 為起點。

| 工具 | 可移除的欄位 | 比對條件 |
| --- | --- | --- |
| `read` | `preview` | 等於檔案顯示內容的前 20 行或目錄清單的前 20 筆，不足 20 時取全部 |
| `read` | `display.text` | 顯示範圍與行數相符，逐行加上正確行號後，與輸出中唯一的 `<content>` 區塊逐字相符 |
| `apply_patch` | `diff` | 等於依原順序在每份 `files[].patch` 後加一個換行字元再串接的結果 |
| `bash` | `output` | 與輸出文字完全一致，包含結尾換行 |
| `todowrite` | `todos` | 各項只含 `content`、`status`、`priority` 三個字串欄位，清單與輸入相同，且序列化後與輸出文字完全一致 |

### 公開工具的離線測試

在公開 repo 根目錄執行下列測試。兩者都使用測試資料，不需啟動 OpenCode 或讀取真實 session。

- `python3 -I -B tools/opencode/test_export_metadata.py` 檢查過濾條件、欄位順序、原生引用與重複過濾結果，成功時顯示 `OK`。
- `python3 -I -B tools/opencode/test_cli.py` 檢查公開入口、說明、兩種匯出模式、檔案大小摘要與實際壓縮結果，成功時顯示 `PUBLIC_CLI_OK`。

Local runtime entry：`~/.local/bin/opencodeTools -> ~/local-ai/bin/opencodeTools`。切換此 symbolic link 須等兩個 repository 完成整合與驗證後再執行。

## Runtime layout

OpenCode global config directory：

```text
~/.config/opencode -> ~/local-ai/config/opencode
```

`config/opencode/opencode.jsonc` 保存 shared behavior。Machine-specific provider/model selection 透過額外的 `OPENCODE_CONFIG` profile overlay 提供；詳細責任邊界見 `config/opencode/README.md`。

## Security boundary

Credential 不屬於任何 Git repository，包括 private repository。

例如：

- `auth.json`
- OAuth access/refresh token
- API key
- SSH private key
- session/cache/database 中的 credential material

Private repository 是 visibility boundary，不是 credential store。

## Where to read next

- 修改 shared OpenCode config：先讀 `config/opencode/README.md`。
- 修改 agent runtime behavior：再讀對應的 `config/opencode/AGENTS.md` 或 `config/opencode/prompts/*.md`。
- 修改某個 skill：從該 skill 的 `SKILL.md` 開始，只在需要時沿著其 references 深入。
- 修改 OpenCode source fork：進入 `opencode/` 後使用該 repository 自己的 maintenance documentation。
- 新增或修改 satellite checkout：先讀 `opencode-satellites/README.md`，再進入該 satellite repository 使用它自己的 maintenance documentation。
- 修改 private profile：進入 `private/` 後使用該 repository 自己的 README / AGENTS 規則。
