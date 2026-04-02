from __future__ import annotations

import argparse
import json

from .live_data import build_live_dataset


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Refresh the live climate overlay dataset used by the dashboard."
    )
    parser.add_argument(
        "--profiles",
        default="data/country_profiles.json",
        help="Path to country profile JSON.",
    )
    parser.add_argument(
        "--base-signals",
        default="data/sample_country_signals.json",
        help="Path to base signal JSON.",
    )
    parser.add_argument(
        "--output",
        default="data/live_country_signals.json",
        help="Path to write the overlay JSON.",
    )
    parser.add_argument(
        "--country",
        action="append",
        dest="countries",
        help="Country code to refresh. Repeat for subsets.",
    )
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()
    payload = build_live_dataset(
        profiles_path=args.profiles,
        base_signals_path=args.base_signals,
        output_path=args.output,
        country_codes=args.countries,
    )
    print(
        json.dumps(
            {
                "generated_at": payload["metadata"]["generated_at"],
                "countries": len(payload["countries"]),
                "sources": payload["metadata"]["sources"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
