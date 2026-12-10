"""Read-only checks of fixed public/official endpoints; no credentials or retries."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib import error, request

ENDPOINTS = {
    "fravega_homepage": "https://www.fravega.com/",
    "fravega_robots": "https://www.fravega.com/robots.txt",
    "mercadolibre_search_without_credentials": "https://api.mercadolibre.com/sites/MLA/search?q=auriculares&limit=1",
}


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Record redirects rather than following arbitrary locations.


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    rows = []
    opener = request.build_opener(NoRedirect())
    for name, url in ENDPOINTS.items():
        row = {"check": name, "url": url,
               "requested_at": datetime.now(timezone.utc).isoformat(),
               "authentication": "none"}
        try:
            req = request.Request(url, headers={"User-Agent": "ShoppingAccessValidation/0.1"})
            with opener.open(req, timeout=15) as response:
                body = response.read(1_000_000)
                row.update(status=response.status, body_sha256=hashlib.sha256(body).hexdigest())
        except error.HTTPError as exc:
            row.update(status=exc.code, error=f"HTTP {exc.code}")
        except (error.URLError, TimeoutError) as exc:
            row["error"] = str(exc)
        rows.append(row)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "checks": rows,
              "interpretation": "Observed environment-specific outcomes, not proof of universal denial or a particular root cause"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
