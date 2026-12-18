# PandocX MCP 1.2.0

MarkdownをDOCX・PPTX・XLSXへ変換するWindows x64向けMCPです。Pandocとmcp-pandocを利用し、Excel出力とSVG保持を追加した派生MCPです。MCP登録名は `pandocx`、プロジェクト名は `mcp-pandocx` です。

## Gitから取得する

GitHubまたはBacklogのリポジトリ画面からclone URLを取得し、置き換えて実行します。両方に同じリリースタグを配布する方式です。

```powershell
git clone --branch v1.2.0 --single-branch <clone-URL> mcp-pandocx
cd mcp-pandocx
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

依存ライブラリやブラウザーはGitに含めず、インストール時に取得します。GitHubとBacklog両方へのpush、タグ更新、開発手順は [Gitによる配布](docs/GIT_DISTRIBUTION.md) を参照してください。

## 導入

uv・Java 21以上・Node.js 22以上をPATHで使える状態にして実行します。Python 3.13は既存環境またはuvによる取得を利用します。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

| 選択 | 取得するもの |
| --- | --- |
| 検証済みバージョン（推奨） | requirements.lock・package-lock.jsonで固定した構成。PlantUMLも固定URLとSHA-256で確認 |
| 最新版 | Python依存、Pandoc、PlantUML、Mermaid、diagramの最新版 |

どちらも別環境へ導入してDOCX・PPTX・XLSXの変換テストを実行し、成功後に切り替えます。取得済み資材はキャッシュを再利用する場合があります。通常起動時には更新しません。

```powershell
.\install.ps1 -Mode validated -Clients 'codex,opencode,hermes'
.\install.ps1 -Mode latest -Clients 'claude-desktop,claude-code,cursor'
```

登録先はCodex、OpenCode V2、Hermes Agent、Claude Desktop、Claude Code、Cursor、VS Code、Copilot CLIから選べます。既存の `pandoc` 登録とは別に `pandocx` を追加するため共存できます。同名の `pandocx` 設定を置換する場合のみ、バックアップ付きの `-ReplaceExisting` を明示します。

## OfficeでSVGを編集する

- **Officeで図の部品を編集する場合**：対応するOffice環境では、SVGを選択して **［図形に変換］** を実行すると、各部品をOfficeの図形として編集できます。必要に応じてグループを解除します。コマンドの有無はアプリ・版・プラットフォームで異なるため、表示されない場合は対応するPowerPointなどで編集して利用します。

元のMarkdownやPlantUML・Mermaidの図ソースを保存してください。Office側の編集は元のMarkdownには反映されません。

手順・制限・公式資料は [OfficeでSVGを編集する](docs/SVG_EDITING.md) を参照してください。Officeでの変換操作は本配布版の実機検証対象に含めていません。

## 更新と復元

標準の導入先は `%LOCALAPPDATA%\mcp-pandocx` です。導入後は、そのフォルダーの `manage.ps1` を使います。

```powershell
.\manage.ps1 -Action update -Mode latest
.\manage.ps1 -Action update -Mode validated
.\manage.ps1 -Action use -Version validated
.\manage.ps1 -Action rollback
```

導入済みの環境への切り替え・復元はネット接続なしでも行えます。未導入バージョンの作成にはダウンロードが必要です。通信障害時は検証済み版でも取得できない場合があり、その際は現在の環境を維持します。

軽量になるのは配布ZIPです。初回のダウンロード量と導入後の依存ファイル容量は同梱版と同程度です。オフライン導入には別配布の同梱版1.0.0を使用してください。この版の `-Offline` 指定では新規導入・更新を中止します。

MCP名は `pandocx`、ツールは `convert-contents`。変換アルゴリズムは維持し、登録名と表示名を変更しています。Office実機の表示・修復警告・拡大品質、全クライアントUI、別PCは未検証です。

詳細：[導入手順](docs/INSTALL.md)、[更新](docs/UPDATE.md)、[構成](docs/ARCHITECTURE.md)、[クライアント](docs/CLIENTS.md)、[検証](docs/TESTING.md)、[第三者情報](THIRD_PARTY_NOTICES.md)。
