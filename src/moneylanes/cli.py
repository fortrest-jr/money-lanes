import argparse
import json
import sys
from pathlib import Path

from moneylanes.bundle import build_html_file
from moneylanes.importers import import_csv_file, import_hledger_csv_file


def _parse_rates(items: list[str] | None) -> dict[str, float]:
    rates: dict[str, float] = {}
    for raw in items or []:
        if "=" not in raw:
            raise ValueError(f"Invalid --rate '{raw}', expected CUR=VALUE")
        code, value = raw.split("=", 1)
        rates[code.strip()] = float(value.strip())
    return rates


def _cmd_build(args: argparse.Namespace) -> int:
    out = build_html_file(Path(args.flows), Path(args.output))
    print(f"Built {out} ({out.stat().st_size} bytes)")
    return 0


def _cmd_import_csv(args: argparse.Namespace) -> int:
    doc = import_csv_file(
        Path(args.csv),
        title=args.title,
        locale=args.locale,
        base_currency=args.base,
        rates=_parse_rates(args.rate),
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    return 0


def _cmd_import_hledger(args: argparse.Namespace) -> int:
    doc = import_hledger_csv_file(
        Path(args.csv),
        title=args.title,
        locale=args.locale,
        base_currency=args.base,
        rates=_parse_rates(args.rate),
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    demo_flows = Path(__file__).resolve().parents[2] / "examples" / "demo" / "flows.json"
    if not demo_flows.exists():
        raise ValueError(
            f"Demo flows file not found at {demo_flows}; run from a repository checkout."
        )
    if args.flows_out:
        flows_out = Path(args.flows_out)
        flows_out.parent.mkdir(parents=True, exist_ok=True)
        flows_out.write_text(demo_flows.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Wrote {flows_out}")
    out = build_html_file(demo_flows, Path(args.output))
    print(f"Built {out} ({out.stat().st_size} bytes)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="moneylanes")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Render flows.json into a standalone HTML file")
    p_build.add_argument("flows", help="Path to flows.json")
    p_build.add_argument("-o", "--output", required=True, help="Output HTML path")
    p_build.set_defaults(func=_cmd_build)

    p_csv = sub.add_parser("import-csv", help="Convert a generic transfers CSV into flows.json")
    p_csv.add_argument("csv", help="Path to CSV file")
    p_csv.add_argument("-o", "--output", required=True, help="Output flows.json path")
    p_csv.add_argument("--title", default="Imported Cash Flow")
    p_csv.add_argument("--locale", default="en")
    p_csv.add_argument("--base", default=None, help="Base sizing currency code")
    p_csv.add_argument("--rate", action="append", help="Sizing rate in CUR=VALUE form")
    p_csv.set_defaults(func=_cmd_import_csv)

    p_hl = sub.add_parser("import-hledger", help="Convert hledger print -O csv into flows.json")
    p_hl.add_argument("csv", help="Path to hledger CSV file")
    p_hl.add_argument("-o", "--output", required=True, help="Output flows.json path")
    p_hl.add_argument("--title", default="Imported hledger Forecast")
    p_hl.add_argument("--locale", default="en")
    p_hl.add_argument("--base", default=None, help="Base sizing currency code")
    p_hl.add_argument("--rate", action="append", help="Sizing rate in CUR=VALUE form")
    p_hl.set_defaults(func=_cmd_import_hledger)

    p_demo = sub.add_parser("demo", help="Generate the built-in synthetic demo")
    p_demo.add_argument("-o", "--output", default="out/demo.html", help="Output HTML path")
    p_demo.add_argument("--flows-out", default=None, help="Optional path to also write flows.json")
    p_demo.set_defaults(func=_cmd_demo)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
