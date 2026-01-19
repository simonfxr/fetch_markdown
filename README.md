# fetch-markdown

Small standalone CLI to fetch a URL and emit Markdown.

If the response looks like HTML (and `--raw` is not set), the page is simplified
with Readability and converted to Markdown.

## Install / run

Run directly from the repo with `uvx`:

```bash
uvx --from . fetch-markdown --url https://example.com
```

## Nix

Run:

```bash
url=https://example.com
nix run . -- --url "$url"
```

Run without cloning (once published on GitHub):

```bash
url=https://example.com
nix run github:simonfxr/fetch_markdown -- --url "$url"
```

Build:

```bash
nix build .#fetch-markdown
```

Dev shell:

```bash
nix develop
```

## Credits

This script is based on the `fetch` MCP server implementation from the Model
Context Protocol servers repository:

- https://github.com/modelcontextprotocol/servers
