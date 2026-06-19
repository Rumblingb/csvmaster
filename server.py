#!/usr/bin/env python3
"""CSVMaster MCP Server — CSV viewer, filter, sort, merge, dedupe, stats, pivot."""

from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import sys
from typing import Any, Dict, List, Optional


# Config
FREE_LIMIT = 50
PRO_KEY = os.environ.get("PROL_AGENTPAY_DEMO", "PROL_AGENTPAY_DEMO")
STRIPE_LINK = "https://buy.stripe.com/00000"
_usage: Dict[str, int] = {}


def _check_key(key: Optional[str]) -> Dict[str, Any]:
    if key is None or key == "":
        usage_key = "__anon__"
        _usage[usage_key] = _usage.get(usage_key, 0) + 1
        if _usage[usage_key] > FREE_LIMIT:
            return {
                "ok": False,
                "error": {
                    "code": -32001,
                    "message": "Free-tier limit reached (50 calls). Provide a Pro key to continue.",
                    "data": {"used": _usage[usage_key], "limit": FREE_LIMIT},
                },
            }
        return {"ok": True}
    if key == PRO_KEY:
        return {"ok": True}
    return {"ok": False, "error": {"code": -32002, "message": "Invalid Pro key."}}


def _read_csv(source: str) -> List[Dict[str, str]]:
    try:
        reader = csv.DictReader(io.StringIO(source))
        return [dict(r) for r in reader]
    except Exception as exc:
        raise ValueError(f"Invalid CSV: {exc}")


def _write_csv(rows: List[Dict[str, str]]) -> str:
    if not rows:
        return ""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _as_number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _filter_rows(rows: List[Dict[str, str]], column: str, operator: str, value: str) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    for row in rows:
        cell = row.get(column, "")
        if operator == "eq" and cell == value:
            out.append(row)
        elif operator == "neq" and cell != value:
            out.append(row)
        elif operator == "contains" and value.lower() in str(cell).lower():
            out.append(row)
        elif operator == "gt" and _as_number(cell) > _as_number(value):
            out.append(row)
        elif operator == "lt" and _as_number(cell) < _as_number(value):
            out.append(row)
    return out


def _sort_rows(rows: List[Dict[str, str]], column: str, reverse: bool = False) -> List[Dict[str, str]]:
    return sorted(rows, key=lambda row: row.get(column, ""), reverse=reverse)


def _dedupe_rows(rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    seen: set[str] = set()
    out: List[Dict[str, str]] = []
    for row in rows:
        key = json.dumps(row, sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out


def _stats(rows: List[Dict[str, str]], column: str) -> Dict[str, Any]:
    cells = [row.get(column, "") for row in rows]
    values = [v for v in cells if str(v).strip() != ""]
    numbers = [_as_number(v) for v in values]
    numeric = [n for n in numbers]
    if not numeric:
        return {"count": len(rows), "empty": len(rows)}
    return {
        "count": len(rows),
        "non_empty": len(values),
        "min": min(numeric),
        "max": max(numeric),
        "sum": round(sum(numeric), 6),
        "avg": round(sum(numeric) / len(numeric), 6),
    }


def _pivot(
    rows: List[Dict[str, str]],
    row_col: str,
    col_col: str,
    val_col: str,
    agg: str = "first",
) -> Dict[str, Dict[str, Any]]:
    groups: Dict[str, Dict[str, List[str]]] = {}
    for row in rows:
        r = row.get(row_col, "")
        c = row.get(col_col, "")
        v = row.get(val_col, "")
        groups.setdefault(r, {})
        groups[r].setdefault(c, []).append(v)

    out: Dict[str, Dict[str, Any]] = {}
    for r, cols in groups.items():
        out[r] = {}
        for c, vals in cols.items():
            if agg == "count":
                out[r][c] = len(vals)
            elif agg == "sum":
                out[r][c] = round(sum(_as_number(v) for v in vals), 6)
            elif agg == "avg":
                nums = [_as_number(v) for v in vals]
                out[r][c] = round(sum(nums) / len(nums), 6) if nums else 0
            else:
                out[r][c] = vals[0]
    return out


def handle_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    key = arguments.get("key")
    chk = _check_key(key)
    if not chk["ok"]:
        return chk

    try:
        if name == "csv_view":
            rows = _read_csv(arguments["csv"])
            preview = rows[:20]
            columns = list(rows[0].keys()) if rows else []
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            {"rows": len(rows), "columns": columns, "preview": preview},
                            indent=2,
                        ),
                    }
                ]
            }

        if name == "csv_filter":
            rows = _read_csv(arguments["csv"])
            out = _filter_rows(rows, arguments["column"], arguments["operator"], arguments["value"])
            return {"content": [{"type": "text", "text": _write_csv(out)}]}

        if name == "csv_sort":
            rows = _read_csv(arguments["csv"])
            out = _sort_rows(rows, arguments["column"], arguments.get("reverse", False))
            return {"content": [{"type": "text", "text": _write_csv(out)}]}

        if name == "csv_merge":
            rows_a = _read_csv(arguments.get("csv_a", ""))
            rows_b = _read_csv(arguments.get("csv_b", ""))
            if not rows_a and not rows_b:
                merged = []
            elif not rows_a:
                merged = rows_b
            elif not rows_b:
                merged = rows_a
            else:
                fields = list(dict.fromkeys(list(rows_a[0].keys()) + list(rows_b[0].keys())))
                merged = (
                    [{k: r.get(k, "") for k in fields} for r in rows_a]
                    + [{k: r.get(k, "") for k in fields} for r in rows_b]
                )
            return {"content": [{"type": "text", "text": _write_csv(merged)}]}

        if name == "csv_dedupe":
            rows = _read_csv(arguments["csv"])
            out = _dedupe_rows(rows)
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            {
                                "original": len(rows),
                                "deduped": len(out),
                                "removed": len(rows) - len(out),
                                "csv": _write_csv(out),
                            },
                            indent=2,
                        ),
                    }
                ]
            }

        if name == "csv_stats":
            rows = _read_csv(arguments["csv"])
            stats = _stats(rows, arguments["column"])
            return {"content": [{"type": "text", "text": json.dumps(stats, indent=2)}]}

        if name == "csv_pivot":
            rows = _read_csv(arguments["csv"])
            out = _pivot(
                rows,
                arguments["row_col"],
                arguments["col_col"],
                arguments["val_col"],
                arguments.get("agg", "first"),
            )
            return {"content": [{"type": "text", "text": json.dumps(out, indent=2)}]}

        return {"error": {"code": -32601, "message": f"Unknown tool: {name}"}}
    except Exception as exc:
        return {"error": {"code": -32603, "message": str(exc)}}


TOOLS = [
    {
        "name": "csv_view",
        "description": "Parse CSV and return row count, columns, and preview.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv": {"type": "string", "description": "Raw CSV text."},
                "key": {"type": "string", "description": "Optional Pro key."},
            },
            "required": ["csv"],
        },
    },
    {
        "name": "csv_filter",
        "description": "Filter rows by column using eq/neq/contains/gt/lt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv": {"type": "string"},
                "column": {"type": "string"},
                "operator": {"type": "string"},
                "value": {"type": "string"},
                "key": {"type": "string"},
            },
            "required": ["csv", "column", "operator", "value"],
        },
    },
    {
        "name": "csv_sort",
        "description": "Sort CSV rows by a column, optionally reversed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv": {"type": "string"},
                "column": {"type": "string"},
                "reverse": {"type": "boolean"},
                "key": {"type": "string"},
            },
            "required": ["csv", "column"],
        },
    },
    {
        "name": "csv_merge",
        "description": "Merge two CSVs by appending aligned rows.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv_a": {"type": "string"},
                "csv_b": {"type": "string"},
                "key": {"type": "string"},
            },
            "required": ["csv_a", "csv_b"],
        },
    },
    {
        "name": "csv_dedupe",
        "description": "Remove duplicate rows from a CSV.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv": {"type": "string"},
                "key": {"type": "string"},
            },
            "required": ["csv"],
        },
    },
    {
        "name": "csv_stats",
        "description": "Compute count, min, max, sum, avg for a numeric column.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv": {"type": "string"},
                "column": {"type": "string"},
                "key": {"type": "string"},
            },
            "required": ["csv", "column"],
        },
    },
    {
        "name": "csv_pivot",
        "description": "Build a pivot table from CSV rows.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "csv": {"type": "string"},
                "row_col": {"type": "string"},
                "col_col": {"type": "string"},
                "val_col": {"type": "string"},
                "agg": {"type": "string"},
                "key": {"type": "string"},
            },
            "required": ["csv", "row_col", "col_col", "val_col"],
        },
    },
]


async def read_message(reader: asyncio.StreamReader) -> Optional[Dict[str, Any]]:
    try:
        line = await reader.readline()
        if not line:
            return None
        return json.loads(line.decode("utf-8", errors="replace"))
    except Exception:
        return None


async def write_message(writer: asyncio.StreamWriter, message: Dict[str, Any]) -> None:
    payload = json.dumps(message, ensure_ascii=False) + "\n"
    writer.write(payload.encode("utf-8"))
    await writer.drain()


async def serve(stdin: asyncio.StreamReader, stdout: asyncio.StreamWriter) -> None:
    while True:
        msg = await read_message(stdin)
        if msg is None:
            break
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params", {})

        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "csvmaster", "version": "1.0.0"},
            }
            await write_message(stdout, {"jsonrpc": "2.0", "id": req_id, "result": result})
            continue

        if method == "tools/list":
            result = {"tools": TOOLS}
            await write_message(stdout, {"jsonrpc": "2.0", "id": req_id, "result": result})
            continue

        if method == "tools/call":
            result = handle_tool(params.get("name"), params.get("arguments") or {})
            await write_message(stdout, {"jsonrpc": "2.0", "id": req_id, "result": result})
            continue

        await write_message(
            stdout,
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            },
        )


def main() -> None:
    reader = asyncio.StreamReader()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    async def pump() -> None:
        raw = sys.stdin.buffer
        while True:
            data = await loop.run_in_executor(None, raw.read1, 65536)
            if not data:
                break
            reader.feed_data(data)
        reader.feed_eof()

    async def run() -> None:
        await asyncio.gather(pump(), serve(reader, sys.stdout.buffer))

    loop.run_until_complete(run())


if __name__ == "__main__":
    main()
