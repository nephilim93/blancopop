# blancopop workspace

## graphify knowledge graph
A graphify graph for this workspace lives at `graphify-out/` (9.5k nodes, built AST-only).

- Before answering architecture or codebase questions, read `graphify-out/GRAPH_REPORT.md` for god nodes and community structure.
- For structured lookups use the `graphify` MCP tools (`query_graph`, `get_node`, `get_neighbors`, `shortest_path`).
- After modifying code in this session, run `~/.local/bin/uv run --project graphify graphify update .` to keep the graph current (AST-only, no API cost).

## ponytail
Lazy-senior-dev mode auto-activates each session via hooks. Adjust with `/ponytail lite|full|ultra`, or `stop ponytail` / `normal mode` to disable.
