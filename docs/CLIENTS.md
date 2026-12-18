# クライアント設定

登録名は全クライアントで `pandocx` です。更新後も同じ `launch.ps1` を参照します。

| 選択名 | 登録先・方法 |
| --- | --- |
| `codex` | `~/.codex/config.toml` の `mcp_servers.pandocx` |
| `opencode` | `~/.config/opencode/opencode.json` の `mcp.servers.pandocx`（V2向け） |
| `hermes` | `HERMES_HOME/config.yaml`、未指定なら `~/.hermes/config.yaml` |
| `claude-desktop` | `%APPDATA%/Claude/claude_desktop_config.json` |
| `claude-code` | `~/.claude.json` のユーザー設定 `mcpServers` |
| `cursor` | `~/.cursor/mcp.json` |
| `vscode` | `code --add-mcp` によるエディター管理のMCP設定 |
| `copilot-cli` | `~/.copilot/mcp-config.json` |

選択した対象だけを変更します。変更前の設定ファイルは隣接する `*.before-pandoc-日時.bak` にバックアップします。既存の同名エントリーは `-ReplaceExisting` がなければ拒否します。自動登録はJSON/TOML/YAMLの標準構文が対象です。コメント付きJSONなどを解析できない場合は、元ファイルを変更せず `examples/` の設定例で手動登録してください。

VS CodeはPATH上の `code` CLIを使用します。標準プロファイル以外や、別のCopilotホストで設定が必要な場合は、そのホストのMCP設定UIから手動登録します。VS Codeエディター管理のMCPとCopilotの各実行ホストの設定は同一とは限らず、別プロファイル・リモート環境への自動反映は保証しません。Visual StudioのCopilotなどは標準のstdio設定例を使って個別に登録してください。

```powershell
.\manage.ps1 -Action examples
```

基本の登録形式は以下です。実際の絶対パス入り設定は `examples/` に出力されます。

```json
{
  "mcpServers": {
    "pandocx": {
      "command": "powershell.exe",
      "args": ["-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "C:/path/to/mcp-pandocx/launch.ps1"]
    }
  }
}
```

登録後はMCPの再読み込み・再起動を行います。クライアントによっては起動の承認操作も必要です。ClaudeのWeb版のようにローカルstdioサーバーを直接起動できない環境は、この配布版の登録対象外です。

公式参考：[Claude Desktop](https://py.sdk.modelcontextprotocol.io/get-started/real-host/)、[Claude Code](https://code.claude.com/docs/en/mcp)、[Cursorの設定入口](https://cursor.com/docs/context/mcp)、[VS Code](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)、[Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers)、[OpenCode](https://opencode.ai/docs/mcp-servers/)。
