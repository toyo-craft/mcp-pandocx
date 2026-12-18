# インストール方法

Windows x64、PowerShell 5.1または7、uv、Java 21以上、Node.js 22以上とnpm、インターネット接続が必要です。Pythonは3.13系列を使用し、未導入ならuvが取得します。Java・Node.js・uvをシステム全体で更新する処理は行いません。

公式導入元：[uv](https://docs.astral.sh/uv/getting-started/installation/)、[Node.js](https://nodejs.org/en/download)、[Java](https://learn.microsoft.com/java/openjdk/download)。

GitHubまたはBacklogからcloneし、PowerShellで実行します。タグを指定した導入は [Gitによる配布](GIT_DISTRIBUTION.md) を参照してください。任意のリリースZIPを展開した場合も同じスクリプトを利用できます。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
.\install.ps1 -Mode validated -InstallRoot 'D:\Tools\mcp-pandocx'
.\install.ps1 -Mode latest -NonInteractive -Fallback validated
```

モードを省略すると検証済み版か最新版を選択できます。検証済み版は固定したバージョンを取得し、最新版は最新の互換性を変換テストで確認します。

標準配置先は `%LOCALAPPDATA%\mcp-pandocx`。ブラウザー起動のWindows制限を避けるため、配置先のフルパスは110文字以内（UTF-16単位）にしてください。管理者権限は不要です。

処理はハッシュ確認→専用環境の作成→依存の取得→変換テスト→使用先切り替えの順です。失敗した候補へ切り替えず、以前の環境や生成済み文書を維持します。

## 登録

```powershell
.\install.ps1 -Mode validated -Clients 'codex,cursor,claude-desktop'
.\manage.ps1 -Action register -Clients 'vscode,copilot-cli'
.\manage.ps1 -Action register -Clients 'codex' -ReplaceExisting
.\manage.ps1 -Action examples
```

既存の同名設定は明示的な置換指定なしに変更しません。登録後はMCPを再起動します。詳細は [CLIENTS.md](CLIENTS.md) を参照してください。

## ダウンロードと障害時

Python依存はPyPI、npm依存はロック記載のレジストリ、ブラウザーはPuppeteerの配布元、PlantUML・Pandoc・diagramは公式GitHubから取得します。プロキシ・証明書・アクセス制限がある場合は、各配布元へ接続できる環境を準備してください。

検証済みPlantUMLはSHA-256を確認します。npmはロックのintegrityを検証し、Python依存は全バージョンを固定します。将来、配布元から固定版が削除されるなど取得できなくなる可能性はあります。その場合は現在の環境を維持し、同梱版や新しい配布版を利用してください。

この版は `-Offline` による新規導入・更新には対応しません。導入済み環境の切り替えは `-Action use`・`-Action rollback` で実行できます。

## 診断・削除

`manage.ps1 -Action doctor`・`list`、各 `releases/<ID>/installation.log`・`release.json` を参照します。削除は各クライアントの登録とMCPを停止した後、確認した導入先フォルダーを対象に行います。バックアップ全体で他の設定変更を消さず、必要なエントリーだけを復元してください。
