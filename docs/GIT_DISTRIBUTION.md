# GitHub・Backlog Gitでの配布

同じコミットとリリースタグを両方へ配布します。バイナリ依存や認証情報はGitに登録しません。どちらからcloneしても同じインストーラーを使用できます。

## 利用者

配布元のclone URLに置き換えて実行します。

```powershell
git clone --branch v1.2.0 --single-branch <GitHubまたはBacklogのclone-URL> mcp-pandocx
cd mcp-pandocx
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

このタグのインストーラーがMCP本体を決め、検証済み版／最新版の選択は依存パッケージの構成を決めます。Gitタグと依存更新は別の操作です。

## 保守者：2つのremote

```powershell
git remote add github <GitHubのclone-URL>
git remote add backlog <Backlogのclone-URL>
git remote -v
```

GitHubはPrivateリポジトリ、Backlogは対象プロジェクト内の空のGitリポジトリを用意します。clone URLは各サービスの画面から取得し、URLへパスワードやAPIキーを含めません。

```powershell
git push github HEAD:refs/heads/main
git push github refs/tags/v1.2.0
git push backlog HEAD:refs/heads/main
git push backlog refs/tags/v1.2.0
```

2回のpushは一括のトランザクションではありません。失敗した側だけ同じコミット・タグを再送し、両方の参照先が一致することを確認します。履歴やリリースタグを強制上書きしません。既存のmainがある場合は通常のマージ・レビューを行います。

## 更新

```powershell
git fetch --tags origin
git switch --detach <新しいリリースタグ>
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

配布元がどちらでも、clone時のremote名は通常originです。実際の名前に置き換えてください。タグを切り替えただけでは稼働中のMCPは変わらず、インストールとMCP再起動が必要です。

## 開発・リリース

改行は.gitattributesでLFに統一します。ソース変更後はPython 3.13でハッシュ一覧を再生成し、変更内容と一緒にコミットします。

```powershell
python .\tools\package.py --manifest-only
git add .
git commit -m "Prepare release"
git tag -a <新しいタグ> -m "Release"
```

必要なら `python .\tools\package.py` で小さなZIPも生成できます。Git接続できない端末へ履歴ごと渡す場合は、`git bundle create <出力先>.bundle --all` を利用できます。
