# fetch-markdown

Small standalone CLI to fetch a URL and emit Markdown.

If the response looks like HTML (and `--raw` is not set), the page is simplified
with Readability and converted to Markdown.

## Install / run

Run directly from the repo with `uvx`:

```bash
uvx --from . fetch-markdown https://example.com
```

If you run into cache permission issues in this environment, you can point the
caches inside the repo:

```bash
UV_CACHE_DIR=.uv-cache UV_TOOL_DIR=.uv-tools NPM_CONFIG_CACHE=$PWD/.npm-cache \
  uvx --from . fetch-markdown https://example.com
```

## Nix

Build:

```bash
XDG_CACHE_HOME=$PWD/.xdg-cache nix build .#fetch-markdown
```

Run:

```bash
XDG_CACHE_HOME=$PWD/.xdg-cache nix run . -- https://example.com
```

Dev shell:

```bash
XDG_CACHE_HOME=$PWD/.xdg-cache nix develop
```

## Credits

This script is based on the `fetch` MCP server implementation from the Model
Context Protocol servers repository:

- https://github.com/modelcontextprotocol/servers
