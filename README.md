# CSVMaster

**CSV viewer, filter, sort, merge, dedupe, stats, and pivot — served as an MCP server.**

## Overview

CSVMaster exposes CSV data operations as MCP tools. Clients can read a CSV once, then call
`view`, `filter`, `sort`, `merge`, `dedupe`, `stats`, and `pivot` through a JSON-RPC stdio API.

It ships with a built-in free-tier limit of 50 calls per session. Pass a Pro key to unlock
unlimited usage.

## Tools

| Tool | Description | Price |
|------|-------------|-------|
| `csv_view` | Parse CSV and return row count, columns, preview. | $9/mo |
| `csv_filter` | Filter rows using eq / neq / contains / gt / lt. | $9/mo |
| `csv_sort` | Sort rows by column (asc / desc). | $9/mo |
| `csv_merge` | Merge two CSVs by aligned columns. | $9/mo |
| `csv_dedupe` | Remove duplicate rows from a CSV. | $9/mo |
| `csv_stats` | Compute count, min, max, sum, avg. | $9/mo |
| `csv_pivot` | Build lightweight pivot tables. | $9/mo |

## Pricing

- Free tier: 50 requests per session.
- Pro: `$9/month` unlimited.

Use Pro key: `PROL_AGENTPAY_DEMO` for demos and evaluation.

## Install

```bash
git clone https://github.com/Rumblingb/csvmaster.git
cd csvmaster
pip install -r requirements.txt
python server.py
```

## Usage example

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"csv_view","arguments":{"csv":"name,score\nA,10\nB,20\n"}}}
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"csv_filter","arguments":{"csv":"name,score\nA,10\nB,20\n","column":"score","operator":"gt","value":"12"}}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"csv_stats","arguments":{"csv":"name,score\nA,10\nB,20\n","column":"score"}}}
```

## Error handling

- `-32001` Free-tier limit reached.
- `-32002` Invalid Pro key.
- `-32003` Server-side CSV conversion error.
- `-32601` Unknown tool or method.
- `-32603` Unexpected exception.

Errors are returned as JSON-RPC result objects, never raised as exceptions.

## Architecture

- Direct MCP stdio server using `asyncio.StreamReader`.
- No FastMCP dependency.
- Python 3.9+ with stdlib plus `mcp>=1.0.0`.
