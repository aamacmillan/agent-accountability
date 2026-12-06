"""Command line entry points for inventory, verification, rendering, and anchoring."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_accountability.anchor import AnchorUnavailable, load_optional_anchor
from agent_accountability.hashchain import LogIntegrityError, verify_log
from agent_accountability.inventory import inventory_path
from agent_accountability.propose import propose
from agent_accountability.render import render_accountability
from agent_accountability.schema_loader import RecordValidationError


def _print_inventory(root: Path, as_json: bool) -> int:
    inventory = inventory_path(root)
    proposals = propose(inventory.items)
    if as_json:
        payload = inventory.to_dict()
        payload["proposals"] = [item.to_dict() for item in proposals]
        json.dump(payload, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return 0
    sys.stdout.write(f"files_scanned {inventory.files_scanned}\n")
    for item in inventory.items:
        sys.stdout.write(
            f"{item.kind}\t{item.name}\t{item.path}:{item.line}\t{item.detail}\n"
        )
    sys.stdout.write("-- proposal --\n")
    for item in proposals:
        person = "yes" if item.human_approver else "no"
        sys.stdout.write(
            f"{item.name}\t{item.granularity}\t{item.record_at}\t"
            f"human_approver={person}\t{item.path}:{item.line}\t{item.rationale}\n"
        )
    for note in inventory.notes:
        sys.stdout.write(f"note: {note}\n")
    return 0


def _print_verify(args: argparse.Namespace) -> int:
    result = verify_log(
        args.log,
        expect_tip=args.expect_tip,
        expect_count=args.expect_count,
    )
    if args.format == "json":
        json.dump(result.to_dict(), sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
    elif result.ok:
        sys.stdout.write(f"ok records={result.records} tip={result.tip_hash}\n")
    else:
        sys.stdout.write(
            f"findings={len(result.findings)} records={result.records} tip={result.tip_hash}\n"
        )
        for finding in result.findings:
            sys.stdout.write(f"line {finding.line}\t{finding.kind}\t{finding.detail}\n")
    return 0 if result.ok else 1


def _anchor(args: argparse.Namespace) -> int:
    result = verify_log(args.log)
    if not result.ok:
        sys.stderr.write("refusing to anchor a log that has verification findings\n")
        return 1
    if not result.payloads:
        sys.stderr.write("refusing to anchor an empty log\n")
        return 1
    seq = result.payloads[-1].get("seq")
    if not isinstance(seq, int):
        sys.stderr.write("last record has no sequence number\n")
        return 1
    adapter = load_optional_anchor(
        args.adapter,
        path=args.store,
        decision_log=args.log,
    )
    receipt = adapter.anchor(tip_hash=result.tip_hash, seq=seq)
    if not adapter.verify(tip_hash=result.tip_hash, seq=seq):
        sys.stderr.write("anchor receipt did not verify\n")
        return 1
    json.dump(receipt.to_dict(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent-accountability")
    sub = parser.add_subparsers(dest="command", required=True)

    inventory = sub.add_parser("inventory", help="list tool definitions, call sites, and proposals")
    inventory.add_argument("root", type=Path)
    inventory.add_argument("--format", choices=("text", "json"), default="text")

    verify = sub.add_parser("verify", help="check a hash-chained decision log")
    verify.add_argument("log", type=Path)
    verify.add_argument("--expect-tip")
    verify.add_argument("--expect-count", type=int)
    verify.add_argument("--format", choices=("text", "json"), default="text")

    render = sub.add_parser("render", help="write ACCOUNTABILITY.md from the template")
    render.add_argument("--root", type=Path, required=True)
    render.add_argument("--log", type=Path, required=True)
    render.add_argument("--output", type=Path, required=True)
    render.add_argument("--system-name", required=True)
    render.add_argument("--anchor-note")

    anchor = sub.add_parser("anchor", help="store the log tip with an anchor adapter")
    anchor.add_argument("--log", type=Path, required=True)
    anchor.add_argument("--adapter", required=True)
    anchor.add_argument("--store", type=Path)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inventory":
            return _print_inventory(args.root, args.format == "json")
        if args.command == "verify":
            return _print_verify(args)
        if args.command == "render":
            destination = render_accountability(
                root=args.root,
                log_path=args.log,
                system_name=args.system_name,
                output=args.output,
                anchor_note=args.anchor_note,
            )
            sys.stdout.write(f"wrote {destination.as_posix()}\n")
            return 0
        if args.command == "anchor":
            return _anchor(args)
    except FileNotFoundError as exc:
        sys.stderr.write(f"not found: {exc}\n")
        return 2
    except (LogIntegrityError, RecordValidationError, AnchorUnavailable, RuntimeError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    sys.stderr.write("unknown command\n")
    return 2


def inventory_main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    return main(["inventory", *args])


def verify_main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    return main(["verify", *args])
