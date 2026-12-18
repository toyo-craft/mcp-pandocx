# 更新・ダウングレード・復元

導入先の `manage.ps1` を使用します。

| 操作 | コマンド |
| --- | --- |
| 一覧 | `.\manage.ps1 -Action list` |
| 最新版を取得・テスト | `.\manage.ps1 -Action update -Mode latest` |
| 固定版を取得・テスト | `.\manage.ps1 -Action update -Mode validated` |
| 導入済み固定版へ戻す | `.\manage.ps1 -Action use -Version validated` |
| 指定IDへ切り替え | `.\manage.ps1 -Action use -Version '<ID>'` |
| 直前へ戻す | `.\manage.ps1 -Action rollback` |

取得・導入・変換テストは別環境で行い、成功した候補だけを使用先に設定します。失敗・中断時は既存環境を維持します。切り替え後はクライアント側のMCPを再起動してください。

検証済み版の定義は配布物のロックと固定URLです。最新版を導入しても書き換えません。最新版から固定版へ戻す際に固定版が未導入なら、先に `update -Mode validated` で作成します。通信障害時は両モードとも新規作成できない場合があります。

更新対象はPython依存、Pandoc、PlantUML、Mermaid CLIとブラウザー、diagramフィルターです。diagramへの既存互換修正を自動適用できない場合は中止します。Java・Node.js・uv・Pythonの系列はこの更新対象外で、Pythonは3.13系列を使用します。MCP本体のコードは新しい配布ZIPで更新します。

旧環境は自動削除しません。導入済みリリースへの切り替え・復元はネットなしでも実行できます。ホストのJava・Node.jsを別途変更した影響までは復元しません。
