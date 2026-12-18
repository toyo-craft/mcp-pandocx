# 構成

```text
mcp-pandocx/
├── install.ps1 / manage.ps1 / launch.ps1
├── manager.py / clients.py
├── validated-downloads.json      固定URL・PlantUMLハッシュ
├── release-manifest.json         配布版と固定構成
├── payload/
│   ├── requirements.lock         Python依存の固定バージョン
│   ├── package-lock.json         npmの固定構成・integrity
│   ├── server.py / office_svg.py / excel_writer.py / excel_svg.py
│   ├── configure.py / filters/ / config/ / templates/
│   ├── vendor/                   フィルター原本・出典・ライセンス
│   └── tests/
├── docs/ / tests/
└── checksums.json
```

wheel、node_modules、ブラウザー、PlantUML JAR、大きな依存ソースアーカイブは配布ZIPに含めません。

```text
%LOCALAPPDATA%/mcp-pandocx/
├── launch.ps1 / manage.ps1
├── state.json / manager.lock
├── package/                      軽量な導入プログラムのコピー
├── examples/
├── cache/uv/ / cache/downloads/
└── releases/<ID>/
    ├── .venv/ / node_modules/ / browser-cache/
    ├── vendor/plantuml.jar
    ├── config/ / tests/
    ├── release.json / installation.log
    └── 変換プログラム
```

候補ごとに独立した環境を作ります。固定版はPythonの固定依存、`npm ci`、固定PlantUMLを使い、最新版は最新の依存解決・公式リリース取得を行います。Puppeteerの導入スクリプトを明示的に実行し、npmの自動フック許可設定に依存させません。

DOCX/PPTX/XLSXの変換コード、固定ランチャー、使用先管理、設定バックアップは従来方式を維持します。配布物のハッシュは破損検出用で、電子署名ではありません。

同梱版1.0.0と同じ導入先へ移行できます。旧リリースと旧同梱資材は自動削除しません。復元用の旧環境も保持するため、導入後の容量まで配布ZIPと同じ小ささになるわけではありません。
