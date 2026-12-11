"""Small live adapter check; outputs historical observations, not recommendations."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

from app.core.config import Settings
from app.models import SearchRequest
from app.stores import AdapterError, build_store_registry


async def check(queries):
    registry = build_store_registry(Settings())
    adapter = registry.get("cetrogar")
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "results": []}
    # One adapter instance shares its bounded in-memory sitemap cache across queries.
    for query in queries:
        request = SearchRequest(query=query, country="AR", limit=1)
        discovery = await adapter.search(request)
        result = {"query": query, "discovery": discovery.model_dump(mode="json"),
                  "offers": [], "detail_failures": []}
        for candidate in discovery.candidates[:3]:
            try:
                offer = await adapter.get_product_details(candidate)
                if offer.price is not None:
                    result["offers"].append(offer.model_dump(mode="json"))
                    break
                result["detail_failures"].append("Product had no verified exact price.")
            except AdapterError as exc:
                result["detail_failures"].append(exc.source.model_dump(mode="json"))
                if exc.source.state == "access_blocked":
                    break
        report["results"].append(result)
    report["status"] = "validated" if all(row["offers"] for row in report["results"]) else "incomplete"
    report["completed_at"] = datetime.now(timezone.utc).isoformat()
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--query", action="append", required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if not 1 <= len(args.query) <= 3:
        cli.error("Use one to three queries")
    report = asyncio.run(check(args.query))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "output": str(args.output),
                      "results": [{"query": row["query"], "state": row["discovery"]["source"]["state"],
                                   "offers": len(row["offers"])} for row in report["results"]]}))
    return 0 if report["status"] == "validated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
