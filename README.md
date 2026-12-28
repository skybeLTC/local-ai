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
- `config/opencode/skills/`（存在時）：可公開的 OpenCode skills；每個 skill 由自己的 `SKILL.md` 與 supporting documentation 負責。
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

**匯出會覆蓋目前目錄的同名檔案。** 將 `SESSION_ID` 換成列表中的實際 ID，執行 `opencodeTools export-session SESSION_ID`，產生 `SESSION_ID.json` 與 `SESSION_ID.json.zst`。兩個工具都使用原生 CLI，不直接查 SQLite。

`opencode session export` 只匯出指定 session 的 settled transcript，不遞迴匯出 child。預設沿 `info`、typed `messages` 和 assistant `content` 原有結構與順序，去除指定的模型／時間／執行統計、已知訊息上與頂層相同的 `sessionID`，以及文字恰為空字串的 reasoning。保留 session、message、tool 的 `id`、關聯 ID、location 與未知 payload。只移除已知 native provider metadata 的內部識別與加密欄位，以及 `tool.state.metadata.model`，不推測 V2 tool content 與 metadata 是否重複，也不遞迴過濾附件。

使用 `--no-filter` 完全不進行過濾，逐位元組保留 OpenCode 原始 JSON，適合備份或 `opencode session import`；預設過濾後的 JSON 不保證能匯入。兩種模式都以 `zstd -19 -T0 -v --rsyncable` 壓縮，並覆蓋同名檔案；產物權限為 `0600`。先在私有暫存目錄完成 JSON 與壓縮驗證，再逐一替換輸出檔；兩檔不是原子交易。預設 JSON 經重新序列化，保留 key／array 順序，但不保證原始空白及縮排。

檔案 URL 可能內含完整 base64 圖片或本機路徑；對話、工具輸出亦可能含有機密資訊。過濾 metadata 不等於去識別化，不可未檢查就加入 Git 或對外分享。依賴 `opencode`、`python3`、`zstd`。

在公開 repo 根目錄執行 `python3 -I -B tools/opencode/test_cli.py` 測試公開入口與實際壓縮流程，成功會顯示 `PUBLIC_CLI_OK`。另執行 `python3 -I -B tools/opencode/test_export_metadata.py` 檢查過濾結果，成功時結束狀態碼為 0。兩者都不讀取真實 session。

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
