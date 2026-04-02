from __future__ import annotations

import asyncio
import json

from .orchestrator import ClimateOrchestrator, build_arg_parser
from .repository import ClimateSignalRepository


def render_report(report) -> str:
    factor_lines = [
        f"  - {factor.label}: {factor.score:+.2f} ({factor.direction})"
        for factor in report.factor_results
    ]
    validation_lines = [
        f"  - {validation.name}: {validation.status} ({validation.score:.2f})"
        for validation in report.validations
    ]
    priority_lines = [f"  - {item}" for item in report.final_direction.investment_priorities]

    lines = [
        f"{report.country.name} [{report.country.code}]",
        f"Groups: {', '.join(report.country.groups)}",
        f"Overall direction: {report.final_direction.direction} ({report.final_direction.overall_score:+.2f})",
        report.final_direction.summary,
        "Factors:",
        *factor_lines,
        "Validation:",
        *validation_lines,
        "Suggested focus:",
        *priority_lines,
    ]
    return "\n".join(lines)


async def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    repository = ClimateSignalRepository(args.profiles, args.signals)
    orchestrator = ClimateOrchestrator(repository)
    reports = await orchestrator.run(args.countries)

    if args.json:
        print(json.dumps([report.to_dict() for report in reports], indent=2))
        return 0

    for index, report in enumerate(reports):
        if index:
            print()
        print(render_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

