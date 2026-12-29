# OpenCode shared config

這個目錄保存可公開、可跨機器共用的 OpenCode behavior configuration。它刻意不綁定特定 provider、帳號或 model；machine-specific provider/model mapping 由額外的 `OPENCODE_CONFIG` profile 提供。

## Entry points

- `opencode.jsonc`：V2 共用主設定，持有共用行為、agent 角色、權限與步數。不另外載入 V1 設定。
- `AGENTS.md`：所有 primary/subagent 都需要進 context 的 global runtime rules。
- `prompts/`：各 agent 的 role-specific contract；只有該角色執行時才需要對應細節。
- `skills/`（存在時）：可公開的 workflow / knowledge skills；每個 skill 由自己的 `SKILL.md` 決定 runtime behavior，README / references 保存 deeper design 與 maintenance detail。
- `skill-reviews/`（存在時）：`skills/` 中英文文字來源的台灣繁中人工檢視版；不是 OpenCode skill source，也不持有第二份 runtime authority。詳細 mapping 與同步規則由 `skill-reviews/README.md` 持有。
- `README.md`：只負責這個 subsystem 的跨檔案架構、authority 與 maintenance boundary。

需要理解某個 agent 時，先看 `opencode.jsonc` 的該 agent，再沿著 `system` 的檔案引用讀對應 `prompts/*.md`。需要理解某個 skill 時，從該 skill 的 `SKILL.md` 開始，不要預先載入整個 skill directory。

## Config layering

共用設定由 global `opencode.jsonc` 載入。每台機器再透過 `OPENCODE_CONFIG` 載入自己的 private profile overlay。

Private profile 負責：

- provider 定義與 endpoint reference
- 預設 `model` 和 `agents.*.model`（含 `agents.title.model`）
- 只有特定 provider/model 才應持有的 model-level or execution options
- 機器專屬或私有 skill 的來源（`skills`）及其命名權限

Public config 不應包含 credential、account identifier、private endpoint 或 machine-specific model inventory。

共用設定與 V2 profile 的 `$schema` 都引用相鄰 `~/local-ai/opencode` 同版建置的 `config.json`。建置方式與輸出位置見該 checkout 的 `SKY_README.md`。若使用獨立的建置目錄，請先將該版已驗證的兩份 schema 放在相鄰 checkout 的相同相對位置，逐檔比對安裝版後再更新引用。若編輯器依符號連結所在目錄解析相對路徑，請從 repo 的實體路徑開啟設定檔。

CLI 偏好設定由 OpenCode 在本機管理。需要本機驗證時，只調整既有偏好設定的 `$schema`，指向同次建置的 `cli.json`。兩者檔名相同，請勿用 schema 覆蓋偏好設定或為此預建空檔。

## 共用角色與未載入的 V1 配套

共用設定依工作職責定義 `general`、`explore`、`scout`、`review`、`critic`，持有角色的 prompt、權限及執行步數。Primary agent 依工作職責分派；實際模型與 variant 由機器 profile 指定。這份共用主設定不載入 V1 Quota 或 V1 Task Model Router；舊 TUI plugin 註冊與其設定留在 Git 歷史。

這是預設分工。需要合併本機與公開查證的 profile 可在原生 `agents` 中停用 `scout`，指定既有 `explore` 使用 [explore-research.md](prompts/explore-research.md) 並只對該角色開啟 `websearch`、`webfetch`。這是同一角色的替代提示，不是新角色或相容別名。未選用的 profile 沿用原分工；派工以當次有效角色與權限為準。

`steps` 仍是 shared execution budget，保留各角色目前的執行步數，不代表模型 reasoning effort；只有實際證據支持時才另行調整。`prompts/build.md` 持有 Primary Agent 的共用委派與驗證規則，依出錯成本調整驗證強度，不採固定流程分級。

## Permission boundary

全域 `permissions` 採限制性預設，再由 agent 開啟角色需要的能力。`general` 可使用 edit、web 與 `diagnosing-bugs`。

Local read-only inspection 原則上不額外阻擋；機密性、隱私或其他明確資料邊界仍優先。External web 即使是 read-only，也屬於 egress boundary，因此只在需要 external/upstream access 的角色開啟：預設為 `build`、`general` 與 `scout`；使用合併查證的 profile 由 `explore` 接手 `scout` 的公開查證能力。

`shell` 維持 `ask` 預設；不要用 command-name allowlist 假裝能可靠判定 read-only，因 shell redirection、pipeline 或其他 composition 仍可造成寫入。Git 發布相關的 shell 資源明確拒絕；這是 OpenCode 的工具規則，不是網路沙箱。

Skill-specific permission 應跟著 skill 本身的 adoption 一起加入；不要預先為尚未存在的 skill 維護 named rule。

## 英文 runtime source 與台灣繁中檢視版

`AGENTS.md` 與 `prompts/*.md` 的英文檔是 OpenCode runtime authority。對本專案自行建立或修改的全英文文字 runtime artifact，使用同層、同 basename 的 `.zh-TW.md` 作同步台灣繁中 mirror，例如：

```text
AGENTS.md <-> AGENTS.zh-TW.md
prompts/build.md <-> prompts/build.zh-TW.md
```

OpenCode skill 的繁中檢視版不放進 `skills/<skill>/` runtime tree。英文來源仍位於 `skills/<skill>/...`，對應繁中檢視版放在 sibling `skill-reviews/<skill>/...`，並保留 skill-relative 結構與 `.zh-TW.md` suffix；完整 mapping 與同步規則見 `skill-reviews/README.md`。

所有繁中檢視版都只供人工 review 與維護，不建立第二份 runtime authority。Runtime config、`SKILL.md` 與 execution references 不得把繁中檢視版當作執行來源。修改英文 authority 時同步更新 mirror；只修改翻譯措辭時不得改變英文 runtime contract。`opencode.jsonc`、程式碼、指令與 logs 等非文字執行產物不因包含英文而建立翻譯副本。

## Runtime-managed package state

OpenCode 可能在 config directory 維護 plugin dependency metadata。以下內容屬於 runtime-managed state，不應從舊 snapshot migration，也不由這個 repository 當成人工維護的 source of truth：

```text
node_modules/
package.json
package-lock.json
bun.lock
```

`config/opencode/.gitignore` 本身是 tracked policy file，但也保留 `.gitignore` self-ignore entry，避免 OpenCode 的 config-directory bootstrap 反覆修改它。

## Documentation placement

文件採 progressive disclosure：

1. `~/local-ai/README.md`：repository map 與 public/private/repository boundary。
2. 這份 README：OpenCode shared-config subsystem 的 architecture 與 authority。
3. `opencode.jsonc`：value-local rationale 與 nearby compatibility constraint。
4. `AGENTS.md` / `prompts/*.md` / `skills/*/SKILL.md`：執行時真正需要的 behavior。
5. skill/plugin/subsystem README 與 references：只在維護該 subsystem 或需要 deeper context 時讀取。
6. `skill-reviews/`：只保存 OpenCode skill 的繁中人工檢視副本，不加入 runtime loading/navigation path。
7. Git commit message：保存 logical change 的 historical rationale 與當次 validation，不取代 current documentation。
