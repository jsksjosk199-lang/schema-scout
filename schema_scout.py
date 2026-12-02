"""Compare the structure observed in two JSON Lines samples."""

import argparse
import html
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

VERSION = "0.1.0"
JSON_TYPES = {
    type(None): "null", bool: "boolean", int: "integer", float: "number",
    str: "string", dict: "object", list: "array",
}


@dataclass
class Shape:
    counts: Counter = field(default_factory=Counter)
    item_slots: int = 0


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate object field")
    return fields


def invalid_constant(token):
    raise ValueError(f"{token} is outside the JSON number grammar")


def observe(value, path, shapes):
    if path not in shapes:
        shapes[path] = Shape()
    profile = shapes[path]
    profile.counts[JSON_TYPES[type(value)]] += 1
    if isinstance(value, dict):
        for name, child in value.items():
            observe(child, (*path, name), shapes)
    elif isinstance(value, list):
        profile.item_slots += len(value)
        for child in value:
            observe(child, (*path, None), shapes)


def sample(path):
    shapes = {}
    with path.open(encoding="utf-8", newline="\n") as source:
        for number, line in enumerate(source, start=1):
            try:
                value = json.loads(
                    line,
                    object_pairs_hook=unique_fields,
                    parse_constant=invalid_constant,
                    parse_int=lambda _: 0,
                    parse_float=lambda _: 0.0,
                )
                observe(value, (), shapes)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{number}:{error.colno}: {error.msg}") from error
            except (ValueError, RecursionError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    if not shapes:
        raise ValueError(f"{path}: expected at least one JSON record")
    return shapes


def describe(path, shapes):
    profile = shapes.get(path, Shape())
    present = sum(profile.counts.values())
    parent = shapes.get(path[:-1]) if path else None
    if not path:
        possible = present
    elif parent is None:
        possible = 0
    elif path[-1] is None:
        possible = parent.item_slots
    else:
        possible = parent.counts["object"]
    return {
        "types": dict(sorted(profile.counts.items())),
        "present": present,
        "possible": possible,
        "presence": "unobserved" if not present else "always" if present == possible else "sometimes",
    }


def compare(before, after):
    changes = []
    for path in sorted(before.keys() | after.keys(), key=lambda steps: (len(steps), json.dumps(steps))):
        old, new = describe(path, before), describe(path, after)
        added = sorted(new["types"].keys() - old["types"].keys())
        removed = sorted(old["types"].keys() - new["types"].keys())
        if not added and not removed and old["presence"] == new["presence"]:
            continue
        status = "added" if path not in before else "removed" if path not in after else "changed"
        changes.append({
            "path": list(path),
            "status": status,
            "before": old,
            "after": new,
            "types_added": added,
            "types_removed": removed,
        })
    return {
        "report_version": 1,
        "records": {"before": describe((), before)["present"], "after": describe((), after)["present"]},
        "changes": changes,
    }


def markdown(report):
    records = report["records"]
    changes = report["changes"]
    lines = [
        "# JSONL shape changes", "",
        f"Records before **{records['before']}**. Records after **{records['after']}**.",
        "", f"Changed paths **{len(changes)}**.",
    ]
    if changes:
        lines.extend(["", "| Path | Status | Before | After |", "| --- | --- | --- | --- |"])
    for change in changes:
        path = "$" + "".join("[*]" if step is None else f"[{json.dumps(step)}]" for step in change["path"])
        safe_path = html.escape(path).replace("|", "&#124;")
        cells = [f"<code>{safe_path}</code>", change["status"]]
        for side in ("before", "after"):
            profile = change[side]
            types = ", ".join(profile["types"]) or "unobserved"
            cells.append(f"{types} ({profile['present']}/{profile['possible']})")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="original JSON Lines sample")
    parser.add_argument("after", type=Path, help="new JSON Lines sample")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--fail-on-change", action="store_true", help="exit 1 when an observed type or presence changed")
    parser.add_argument("--version", action="version", version=f"schema-scout {VERSION}")
    args = parser.parse_args(argv)

    try:
        report = compare(sample(args.before), sample(args.after))
    except (OSError, ValueError) as error:
        print(f"schema-scout: {error}", file=sys.stderr)
        return 2

    print(json.dumps(report, indent=2) if args.format == "json" else markdown(report))
    return int(args.fail_on_change and bool(report["changes"]))


if __name__ == "__main__":
    raise SystemExit(main())
