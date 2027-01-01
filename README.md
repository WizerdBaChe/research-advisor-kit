<div align="center">

# research-advisor-kit

**一位研究顧問加一位文獻員：先判斷你的研究卡在哪一步、下一步該做什麼；需要文獻時，派文獻員去查，而且每一句引用都要能對回原文。**

兩個 Claude Code skill（scientific-research-guide 研究顧問、literature-search-extract 文獻檢索與抽取）＋ 擋住付費出版商自動抓取的 hook ＋ 引用查核工具 ＋ 新增研究領域時用的檢查工具 ＋ 雙側驗收腳本。

**繁體中文** · [English](README.en.md)

[![release](https://img.shields.io/github/v/release/WizerdBaChe/research-advisor-kit?style=flat-square)](https://github.com/WizerdBaChe/research-advisor-kit/releases/latest)
[![code: MIT](https://img.shields.io/badge/code-MIT-22863a?style=flat-square)](LICENSE)
[![docs: CC BY 4.0](https://img.shields.io/badge/docs-CC_BY_4.0-22863a?style=flat-square)](LICENSE-DOCS)
[![Claude Code skill](https://img.shields.io/badge/Claude_Code-skill-1f2328?style=flat-square)](AGENTS.md)
[![Python 3.12](https://img.shields.io/badge/python-3.12_tested-1f2328?style=flat-square)](docs/DEVELOPER.md#環境)
[![Windows 11](https://img.shields.io/badge/Windows_11-tested-1f2328?style=flat-square)](docs/DEVELOPER.md#環境)

[看範例](#一眼看懂) · [用途](#用途適合拿來做什麼) · [用法](#用法) · [限制](#限制) · [開發者文件](docs/DEVELOPER.md) · [給 agent 的入口](AGENTS.md) · [版本紀錄](CHANGELOG.md)

<img src="docs/assets/hero.png" alt="左側是一個研究問題卡片（三組實驗數據該用哪個統計檢定）；中間是顧問的三個步驟：定位 Tier 5 分析、需要文獻值時以請求契約派給文獻員、引用前由 citecheck 逐條比對原文；右側是 citecheck 的實際輸出節錄，原文片段逐字存在時 support 為 OK，把數字 22 改成 48 um 之後 support 為 FAIL。" width="960">

<sub>上圖由 <code>docs/assets/build_assets.py</code> 實際執行本 repo 的工具產生。左側問題取自隨附評測案例；右側兩段是 <code>citecheck.py</code> 對隨附測試資料（一筆銀薄膜量測引用）的真實輸出，一筆原樣、一筆把數字 22 改成 48，用來示範查核，不是左側問題的答案。圖內標籤為繁體中文。</sub>

</div>

## 它解決什麼

請 AI 幫忙做研究，常見兩種壞結果：

- **方法上**：你問「下一步做什麼」，它直接給一堆建議，卻沒先弄清楚你在研究的哪個階段、前面漏了什麼（例如沒先定排除標準，資料收完才發現選樣偏誤）。
- **文獻上**：它給你一串看起來很像真的引用。DOI 對得上、作者也對，**但那篇論文根本沒講那句話**，或者數字記錯了。這種錯最難發現，因為讀者看到引用很多反而更放心。

這個 kit 把兩件事拆給兩個角色：

| | 角色 | 你得到的 | 怎麼守住 |
|---|---|---|---|
| **① 研究顧問**（scientific-research-guide） | 方法論副駕 | 定位你在 7 層框架（Tier 0 題目框架 → Tier 7 迭代整合）的哪一步；針對你問的問題回答下一步與理由，漏掉的前提和後面會出問題的風險一併指出；研究計畫、統計分析計畫、V&V 報告等文件範本 | 五道關卡：先定位再建議、方法與標準先查證再講、不捏造資料和結果、沒經你同意不改資料也不換模型、文件預設開新檔、下游出問題就回到上游那一層 |
| **② 文獻員**（literature-search-extract） | 顧問需要文獻時派出去的服務，也可以直接找它 | 依需求抽取的證據表、參數表、方法比較、附註書目，每筆附出處位置與存取等級 | 每個關鍵主張寫進證據帳本 (evidence ledger)：引用的原句必須逐字出現在取回的原文、主張裡的數字必須出現在原句；查不到就寫「查不到、去哪裡查過」，不編 |

## 一眼看懂

<table>
<tr>
<td width="50%" valign="top">

**引用查核：改一個數字就被抓到**<br>
<sub>同一筆證據帳本，原樣的原句判 OK；把 22 μm 改成 48 μm，判 FAIL（原句不在原文裡）</sub>

<img src="docs/assets/panel-citecheck.png" alt="citecheck 兩次執行的完整輸出：同一條聲明與同一份原文，原文裡找得到時 support 為 OK；把數字 22 改成 48 um 後，原文裡找不到，support 為 FAIL；第一次 numeric 為 OK、合計 0 FAIL 4 WARN，第二次 numeric 為 WARN、合計 1 FAIL 5 WARN。" width="100%">

</td>
<td width="50%" valign="top">

**出版商存取政策：程式不碰禁止自動讀取的資料庫**<br>
<sub>同一個工具、同一個 session：arXiv 放行，IEEE Xplore 直接擋下並說明改走哪條路</sub>

<img src="docs/assets/panel-hostguard.png" alt="同一個 hook 與同一個 WebFetch 工具，開放取用的 arxiv.org 靜默放行；標為 agent_banned 的出版商主機被拒絕，拒絕理由列出替代作法：查詢元資料 API、找開放副本，或把文件交給使用者。" width="100%">

</td>
</tr>
<tr>
<td colspan="2" valign="top">

**新增研究領域：表單沒填完就過不了檢查**<br>
<sub>在領域清單加一列卻沒建檔：1 個 FAIL；放進沒填的範本：11 個 FAIL（每個必要欄位都要填）</sub>

<img src="docs/assets/panel-lint.png" alt="在 _routing.md 新增一列 demo_domain.md 後執行 profile-lint：沒有檔案時 1 個 FAIL（缺檔）；只複製沒填的 _template.md 之後 11 個 FAIL（範本結構未填）。" width="100%">

</td>
</tr>
</table>

## 用途（適合拿來做什麼）

- **研究卡住時問方向**：「我的實驗做完了，接下來可以直接寫論文嗎？」「三組 n=6 該用哪個檢定？」「投稿前還缺什麼？」顧問先定位階段，再給下一步和理由。
- **查文獻值、做證據表**：「幫我找 X 的文獻值，做成參數表」「這篇 paper 的 Methods 重點」「教科書怎麼定義 X」。文獻員回傳的每一列都帶出處位置、存取等級，以及缺口（查不到的部分）。
- **核對你手上已有的引用**：把要引用的句子和來源寫進證據帳本，`citecheck.py` 檢查原句在不在原文、數字對不對、書目資料和撤稿狀態。
- **送出去之前自我對帳**：讓沒寫過這份稿的讀者，檢查裡面的數字、圖和引用彼此對不對得上、和出處對不對得上，分七種問題（[清單](reference-impl/references/writing-norms/self-consistency.md)）。這是寫下來的做法，沒有程式強制。
- **給自己的研究領域建「領域檔」**：照 `domain-expansion-guide.md` 和 `_template.md` 寫你的領域知識（物理限制、常見誤用、典型數值範圍、要主動提醒的陷阱），用 `profile-lint.py` 檢查格式、用 `eval-impact.py` 看改動會影響哪些測試案例。
- **讓 agent 的抓取行為守規矩**：hook 依政策檔擋下禁止程式存取的出版商；遇到驗證碼或反爬蟲頁就交給你自己開，不會換身份重試。

**不適合**：要它替你做研究決定（顧問只給建議，決定是你的）；要它下載付費全文；不附出處的大範圍主題綜述；沒有人會核對的大量自動引用。

## 用法

### 交給你的 agent 安裝

把下面這段貼給 Claude Code（或其他能讀檔、跑 Python 的 agent）：

```text
請讀 https://github.com/WizerdBaChe/research-advisor-kit/tree/v1.3.1 的 AGENTS.md（固定用 v1.3.1 這個版本，不要用 main），照它的步驟：
1. 先跑 verify/run_controls.py，把結果和 verify/controls_run.txt 對照後告訴我；
2. 列出 docs/BUILD-SPEC.md §8 裡要對應到我環境的設定（資料夾、環境變數、兩個 hook 的註冊），等我確認；
3. 確認後把兩個 skill、hook 和工具裝進我的 ~/.claude。
不要改任何檢查的判定，也不要改 hooks/literature-host-policy.json（唯一例外：patents.google.com 那列的 owner_tool 佔位字樣，先問我要改成我自己的工具還是刪掉，我說好才動）；有不一致就回報給我。
```

### 裝好之後怎麼叫它

| 你說 | 誰接手 | 會發生什麼 |
|---|---|---|
| 「我的研究卡在…」「下一步該做什麼」「這個實驗怎麼設計」 | 研究顧問 | 定位階段 → 回答你問的、指出下一步；需要文獻時，用固定格式的請求單派給文獻員 |
| 「幫我找 X 主題的論文」「查這個參數的文獻值」 | 文獻員 | 拆需求 → 搜尋 → 標存取等級 → 抽取 → 引用查核 → 交付，附缺口（查不到的部分）與可信度 |
| 「幫我找 5 篇 X 的論文做 evidence table」 | 文獻員（顧問不插手） | 純找文獻的請求，顧問不跑診斷 |

### 不裝 agent，30 秒自己試一次引用查核

需要 Python 3.12 以上，不需要 API 金鑰、不需要網路（`--offline`）。在 repo 根目錄：

```text
python -X utf8 reference-impl/skills/literature-search-extract/verify/citecheck.py reference-impl/skills/literature-search-extract/loop/tests/fixtures/good-run/ledger.jsonl --offline
```

會看到 `OK support`（原句在原文裡）與 `OK numeric`（主張的數字在原句裡），結尾 `0 FAIL`。
接著打開同資料夾的 `ledger.jsonl`，把 `support_span` 裡的 `22 um` 改成 `48 um` 再跑一次，`support` 變成 `FAIL`——原文裡沒有這句。
（範例是虛構的測試資料；其餘幾行 WARN 是因為它沒有走 `fetchsrc.py` 取回，所以沒有來源紀錄。試完記得改回來。）

### 自己手動跑工具

```text
python -X utf8 reference-impl/skills/literature-search-extract/verify/citecheck.py <run>/ledger.jsonl
python -X utf8 reference-impl/skills/literature-search-extract/connectors/access_policy.py --url <網址> --check
python -X utf8 reference-impl/skills/scientific-research-guide/tools/profile-lint.py
```

### 加一個你的研究領域

1. 讀 `domains/domain-expansion-guide.md`（什麼時候該開新領域、什麼時候擴充既有的、7 個必要節點、品質清單）。
2. 複製 `domains/_template.md` 成 `domains/<你的領域>.md`，填完。
3. 在 `domains/_routing.md` 的 Manifest 加一列（觸發關鍵字寫「提問的人會打的字」，不是答案）。
4. 跑 `profile-lint.py`（0 FAIL 才算格式正確），再跑 `eval-impact.py --update-baseline`。

## 運作流程

<img src="docs/assets/flow.zh-TW.png" alt="運作流程圖：你的研究問題先交給研究顧問判斷階段；不需文獻時直接給出下一步與理由，需要文獻時派給文獻員；只找文獻的請求直接交給文獻員。文獻員依需求搜尋，再判斷這個出版商准不准程式讀取：准就抽取內容並記下頁碼或表號，禁止或遇到驗證碼就交給你自己開、記為缺口。抽取的內容經過引用查核，對不上就改寫或刪掉那句主張（刪掉的記為缺口）；原句在原文就交付結果（出處、缺口、可信度），交回顧問寫成下一步與理由；只找文獻時書單直接給你，不做階段診斷。藍色主路徑標 1 到 7 號，灰色是旁支，紅色虛線是退回。" width="100%">

<sub>圖由 <a href="docs/assets/flow.build.mjs"><code>docs/assets/flow.build.mjs</code></a> 產生：每個節點與連線都對應兩份 SKILL.md 的段落（對照表在 <a href="docs/DEVELOPER.md#readme-流程圖對照">開發者文件</a>），並附幾何自檢與故意畫壞的對照。引用查核除了原句在不在原文，也檢查主張裡的數字有沒有出現在原句、書目資料與撤稿狀態。</sub>

<details><summary>文字版（mermaid）</summary>

```mermaid
flowchart LR
  Q[你的研究問題] -->|1| A[先判斷階段]
  A -->|不需文獻| D[下一步與理由]
  A -->|2 需要文獻| L[依需求搜尋]
  Q -->|只找文獻| L
  L -->|3| H{准不准讀取}
  H -->|4 准| X[抽取內容]
  H -->|禁止或驗證碼| U[交給你自己開]
  X -->|5| C{引用查核}
  C -.->|對不上：改寫或刪除| X
  C -->|6 原句在原文| R[交付結果]
  U -->|列為缺口| R
  R -->|7 交回顧問| D
  R -->|只找文獻| O[書單直接給你]
```

</details>

## 這版有什麼（v1.3.1）

- **v1.3.1**：工程量測多一條規則，用在「拿人的眼睛或喜好當量尺」的比較：問題用當事人自己的話，大量製作前先請他答五組左右（其中一組重複），他覺得沒差、重複那組前後答得不一樣、或和模型答案相反的差異，就不交給模型評。程式沒有變。
- **v1.3.0 新增**：
  - [自我對帳清單](reference-impl/references/writing-norms/self-consistency.md)：一份有數字、圖或引用的內容，送出前或拿別人的數據當基準前，請沒寫過它的讀者對一次：前後對不對得上、和原文對不對得上，分七種問題。顧問的投稿清單、接手資料的步驟、文獻員寫成檔案的報告都指向它。沒有程式強制。
  - 引用查核多了一道「支撐審查」(`supportcheck.py`)：讓沒寫過主張的讀者，逐條看引用的段落撐不撐得住主張。`citecheck.py` 也會抓「數字對、單位錯」。
  - 查過的主張會記得：抓取前先說這篇本機已經有哪些（`ALREADY HELD`）。
  - 研究顧問的指示變短，不再固定回六段診斷，改成直接回答你問的。
  - 修正：引用查核的自我測試在 2027-01-01 起會失敗一例（v1.2.0 也會）。
  - 驗收：20 項控制全數通過。
- **v1.2.0 新增**：
  - 顧問多了「工程量測回合」的路徑：跑測速、跑分、調參、比較設定或選型實測之前，先讀 `references/engineering-measurement.md`（開跑前一頁預先登記、跑法紀律、對照預測的檢討、`prereg:` 行）；第 4–5 層的選模問題也多一列路由。原環境的「本機統計樞紐」筆記不隨附，沒有就跳過那一步。
  - 文獻主機 hook：政策列可以帶 `owner_tool`（負責該主機取回的本機工具）；被拒時第一個建議就是它，允許的取回動作則每 session 每主機通知一次。隨附的 patents.google.com 列指向原環境的工具，所以只是佔位字樣：改成你自己的工具或刪掉這個欄位。政策檔 59 → 64 列（新增 DataCite 後設資料 API、Google 與 Cloudflare 官方文件主機、兩個禁止 agent 存取的 AWS 主機）。其中 `row_admission` 記的是原作者的長期裁示，不是你的：你的 agent 要用它新增主機列之前，需要你自己的裁示。
  - `fetchsrc.py` 每個 run 會寫一份「待你開啟清單.md」（給使用者看）：列出被拒絕的來源、原因與回交方式；`citecheck.py` 在 Crossref 回 404 後改問 DataCite（Zenodo 等）。
  - 聯絡信箱的環境變數改名為 `LSE_CONTACT_EMAIL`（仍是選用、只送給 arXiv、預設空白）；金鑰保護 hook 改以憑證檔名為錨，K4 仍是 57/57。
  - 驗收：19 項控制全數通過（K1k 112 例、沒裝 PyMuPDF 時 92 例；K2 78 例通過、3 例略過）。
- **v1.1.0 新增**：
  - 文獻員多四種「整批文獻」輸出格式（共 12 種）：前提普查、方法分布、概念譜系、研究者系譜（判斷一批結果是同一派系還是各自獨立）；格式要先收齊至少 5 篇來源，只描述這一批、不替整個領域下結論。
  - `verify/apabib.py`：由 DOI 或 arXiv 編號向註冊機構取回紀錄、產生 APA 7 參考文獻，不手打；取不到的編號只印「需人工確認」、不給條目，可與某個 run 的帳本比對作者順序與年份。
  - 登記一個 run 之後，若集中書目（`inbox.py bib` 匯出的 RIS）漏了這個 run 的來源，`register` 會在 stderr 通知，並附重新匯出的指令（加 `--export-bib` 才會立刻匯出，因為匯出要連網且慢）。
  - 教科書工具：匯出清理、目錄頁檢查、圖說擷取；OCR 多了 rapidocr 與 VLM 兩種引擎，依頁面類型選擇（教科書庫要自備，本 repo 驗不到）。
  - 兩個 hook 收窄與整理：金鑰保護不再擋 `curl https://…/.env` 這類遠端網址路徑與 JS 的 `el.dataset.key`（`file://` 與本機路徑仍擋；金鑰檔測試 50/53 → 57/57）；文獻主機 hook 的通知每 session 每主機最多一次（隨附 `hooks/notice_budget.py`），被拒的呼叫不再留下計次紀錄。
  - 驗收：`loop/tests` 由 54 例增為 77 例通過（另 2 例連網測試預設略過；沒裝 PyYAML 時是 76 例通過、3 例略過）；19 項控制仍全數通過。三個測試檔有宣告修改，見 `docs/BUILD-SPEC.md` §9 E8–E10。
  - **限制**：登記後呼叫的「研究關聯圖譜」不隨附（找不到就略過）；系譜格式一律手建。見下方「限制」。
- **v1.0.2 修正（來自外部 agent 的審閱）**：全空白的引用原句、讀不懂的帳本列、空帳本、缺 `run.json` 的 run，以前會被放過，現在一律判失敗；
  引用查核有 FAIL 的 run 不能再登記為已交付；`fetchsrc.py` 跟轉址時每一跳先判協定與禁用主機，DOI 轉到被禁的出版商時那一跳不會送出（每 run 上限只算最後落地的主機）；
  驗收不再讀你機器上已安裝的設定、沒有 PyMuPDF 也能跑；顧問的統計判斷表改正（小樣本不再優先 Bootstrap、預設 Welch、加入事後比較與混合模型）並附出處。
- v1.0.1：「運作流程」改成由腳本產生的讀者版流程圖，每個節點對應 SKILL.md 段落。

v1.0.0 起就有：

- 兩個 skill 完整公開：方法文件、腳本、schema、測試；去識別化後的位元組副本（`reference-impl/`）。
- 一起出貨的 hook：出版商存取政策（`literature_host_guard.py` ＋ 政策檔）與 API 金鑰保護（`secret_file_guard.py`），各附測試。
- **領域檔不隨附**：原環境的領域知識集中在少數研究方向，公開版只留「怎麼新增、怎麼維護」的規則、範本與檢查工具，領域清單是空的。
- 驗收腳本 K1–K9，每一項印出「正確版 vs 故意弄壞版」兩個值；本機紀錄 20 項全部通過，2 項需要本機教科書庫而無法判定（不計入）。

## 你想要……就讀……

| 你想要 | 讀 |
|---|---|
| 知道哪些規則是程式擋的、哪些靠 agent 自律 | [`docs/EVIDENCE.md`](docs/EVIDENCE.md) 的 Enforcement map |
| 看驗收實際跑出什麼 | [`verify/controls_run.txt`](verify/controls_run.txt) |
| 改造成自己的版本、看結構圖 | [`docs/DEVELOPER.md`](docs/DEVELOPER.md)、[`docs/BUILD-SPEC.md`](docs/BUILD-SPEC.md) |
| 讓 agent 安裝 | [`AGENTS.md`](AGENTS.md) |
| 只讀不執行的 agent 入口 | [`llms.txt`](llms.txt) 的 Read-only route |
| 方法本身 | [研究顧問 SKILL.md](reference-impl/skills/scientific-research-guide/SKILL.md)、[文獻員 SKILL.md](reference-impl/skills/literature-search-extract/SKILL.md) |
| 新增研究領域 | [`domain-expansion-guide.md`](reference-impl/skills/scientific-research-guide/domains/domain-expansion-guide.md)、[`_template.md`](reference-impl/skills/scientific-research-guide/domains/_template.md) |

## 限制

- **引用查核是篩子，不是證明**：`citecheck.py` 證明的是「原句確實在取回的原文裡、數字有出現」；**那句原文是否真的支持你的主張，腳本判不了**。支撐審查是另一個代理人讀的（原環境以已知答案的題組量過，題組全是摘要、錯誤很乾淨，數字只能當上限；數字在 [`verification-gate.md`](reference-impl/skills/literature-search-extract/references/verification-gate.md) 的 "The support reading" 一節），重要的結論仍要你自己看原文。哪些規則是程式強制、哪些只是流程規則，見 [`docs/EVIDENCE.md`](docs/EVIDENCE.md) 的 Enforcement map。
- **防粗心，不防刻意繞路**：閘門擋得住「憑記憶打一句引文」「抄錯數字」「沒走 `fetchsrc.py` 取回」；擋不住一個刻意規避的 agent——來源紀錄沒有簽章、hook 只看字面上的網址。細節見 [`docs/EVIDENCE.md`](docs/EVIDENCE.md)「不宣稱」。
- **顧問的判斷大多是流程規則**：定位階段、怎麼回答、不擅自動你的資料，是 agent 照 SKILL.md 做的，沒有程式強制；隨附的評測案例只有 5 題，評的是「規則有沒有接上」，不是「建議對不對」。
- **沒有領域知識**：領域清單是空的，顧問只用通用框架回答；要有領域深度，得自己寫領域檔。
- **不幫你繞過付費牆**：被政策禁止或遇到反爬蟲的來源，一律列為「沒取到、交給使用者」。政策檔的主機清單是某個時間點的實測，出版商條款會變。
- **只在 Windows 11 + Python 3.12 實測**（需要 3.12 以上，套件見 `verify/requirements.txt`；不需要 API 金鑰）；macOS 上有外部讀者量到的三項失敗已修正，但修正後沒在 macOS 重跑。本機教科書庫與 Zotero 連接器要用你自己的資料，乾淨環境下教科書工具的自我測試只能回報「無法判定」。
- **拒絕訊息有兩處原樣保留的瑕疵**：政策檔某一列（以及 `search-sources.md` 的同一段）的依據引文在原環境就被截斷（句中斷在 "through an entitled se"）；拒絕訊息指向的誤判回報工具 `tools/hook-deny-lint/report_fp.py` 沒有隨附。兩者不影響放行／拒絕的判定。
- **有些文字指向原環境的工具，本 repo 沒有**：`runs.py register` 登記完會去呼叫原環境的「研究關聯圖譜」（人與論文的關係圖，`tools/research-graph/`），研究者系譜格式也建議先查它；本 repo 不出貨這個工具，找不到就略過、登記結果不變，系譜表一律手建（`output-templates.md` §12 的 `rg.py independence` 也一樣）。抽取時「遇到未定義的名稱要先查」這一步原本用原環境的 `tools/term-log/termlog.py`，同樣不隨附，改為手動查、並在交付裡寫明查了什麼或「未查」。政策檔 patents.google.com 那列的 `owner_tool` 也指向原環境的專利工具（出貨版只留佔位路徑）：改成你自己的工具或刪掉該欄位；文獻員提到的 `recall.py`（用字找查過的主張）不隨附，改用 `loop/holdings.py have`；顧問提到的「本機統計樞紐」是原作者的私人筆記，沒有就跳過。完整清單在 `verify/unshipped_paths.txt`。
- 更多限制與人工驗收清單：[`docs/DEVELOPER.md`](docs/DEVELOPER.md#限制)。

## 作者

巴哲 BaChe · [GitHub](https://github.com/WizerdBaChe) · [網站](https://wizerdbache.com/) · [YouTube](https://www.youtube.com/@wizerdbache) · [Threads](https://www.threads.com/@wizerd.bache)

## 授權

程式碼 [MIT](LICENSE)；文件與圖片 [CC BY 4.0](LICENSE-DOCS)；第三方材料見 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
