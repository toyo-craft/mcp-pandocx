# 第三者ソフトウェア

依存ツールのバイナリやwheelは同梱しません。取得するソフトウェアには各配布元の利用条件が適用されます。

- mcp-pandoc: https://github.com/vivekVells/mcp-pandoc （MIT）
- Pandoc: https://github.com/jgm/pandoc （GPL）
- PlantUML: https://github.com/plantuml/plantuml （公式GPL版。固定URL・ハッシュはvalidated-downloads.json）
- diagram: https://github.com/pandoc-ext/diagram （MIT。原本・ライセンス・互換差分をpayload/vendorに同梱）
- Mermaid CLI: https://github.com/mermaid-js/mermaid-cli （MIT）
- Puppeteerとブラウザー: 取得物のライセンスと第三者通知を参照
- XlsxWriter: https://github.com/jmcnamara/XlsxWriter （BSD 2-Clause）
- resvg-py / lxml等: 取得した配布物のdist-infoと各配布元を参照

Pythonの固定構成は `payload/requirements.lock`、npmは `payload/package-lock.json`、フィルターの出典は `payload/vendor/provenance.json` に記録しています。導入後の使用バージョンと主要ファイルのハッシュは各リリースの `release.json` に保存します。取得した依存を再配布する場合は、その構成の配布条件・ソース・ライセンス情報も確認してください。
