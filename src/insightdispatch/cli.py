"""Command-line interface for InsightDispatch."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from insightdispatch import __version__
from insightdispatch.config import DEFAULT_GROQ_MODEL, RuntimeSettings
from insightdispatch.errors import InsightDispatchError
from insightdispatch.pipeline import PipelineOptions, run_pipeline


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser used by console and module entry points."""

    parser = argparse.ArgumentParser(
        prog="insightdispatch",
        description=(
            "Analyze a CSV locally, create a Markdown report and chart, and optionally use "
            "Groq or deliver the result to Slack."
        ),
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        help="CSV file to analyze; omitted only when --data-dir contains exactly one CSV",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="directory used for single-file discovery (default: data)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="directory for the report and chart (default: output)",
    )
    parser.add_argument(
        "--delimiter",
        default=",",
        help="single-character CSV delimiter (default: comma)",
    )
    parser.add_argument(
        "--max-rows",
        type=_non_negative_integer,
        default=100_000,
        metavar="N",
        help="maximum rows to process; use 0 for no limit (default: 100000)",
    )
    parser.add_argument("--no-chart", action="store_true", help="skip PNG chart generation")
    parser.add_argument(
        "--ai",
        action="store_true",
        help="send aggregate statistics to Groq for an executive brief",
    )
    parser.add_argument(
        "--model",
        help=f"Groq model override (default: GROQ_MODEL or {DEFAULT_GROQ_MODEL})",
    )
    parser.add_argument(
        "--share-category-values",
        action="store_true",
        help="include leading category labels in the Groq payload (privacy opt-in)",
    )
    parser.add_argument(
        "--slack",
        action="store_true",
        help="deliver the completed report and chart to Slack",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        help="dotenv file to load instead of ./.env",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.share_category_values and not args.ai:
        parser.error("--share-category-values requires --ai")
    if len(args.delimiter) != 1 or args.delimiter in {"\r", "\n", "\0"}:
        parser.error("--delimiter must be exactly one character")

    try:
        settings = RuntimeSettings.load(
            dotenv_path=args.env_file,
            model_override=args.model,
        )
        result = run_pipeline(
            PipelineOptions(
                input_path=args.input,
                data_dir=args.data_dir,
                output_dir=args.output_dir,
                delimiter=args.delimiter,
                max_rows=args.max_rows or None,
                create_chart=not args.no_chart,
                use_ai=args.ai,
                deliver_to_slack=args.slack,
                include_category_values=args.share_category_values,
            ),
            settings,
        )
    except InsightDispatchError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(
            f"Unexpected failure ({type(exc).__name__}). No credential values were logged.",
            file=sys.stderr,
        )
        return 1

    print(f"Analyzed: {result.input_path}")
    print(f"Rows processed: {result.summary.processed_rows:,}")
    print(f"Report: {result.report_path}")
    print(f"Chart: {result.chart_path if result.chart_path else 'skipped'}")
    print(f"AI brief: {'included' if result.used_ai else 'not requested'}")
    print(f"Slack: {'delivered' if result.sent_to_slack else 'not requested'}")
    return 0


def _non_negative_integer(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return parsed
