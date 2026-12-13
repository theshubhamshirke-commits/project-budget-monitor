"""Download the published GPU table and keep a rebuildable price snapshot."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import requests

SOURCE = "https://raw.githubusercontent.com/huggingface/hub-docs/main/docs/hub/spaces-gpus.md"
DESTINATION = Path(__file__).resolve().parent / "data" / "gpu_rates.csv"


def read_gpu_prices(markdown):
    rates = {}
    skipped = 0
    in_gpu_section = False
    price_column = None
    for line in markdown.splitlines():
        line = line.strip()
        if line.startswith("#"):
            if in_gpu_section:
                break
            in_gpu_section = line == "### GPU"
        if not in_gpu_section or not line.startswith("|"):
            continue
        fields = line.strip("| ").split("|")
        name = fields[0].strip()
        if "Hardware" in name and "Hourly Price" in line:
            columns = []
            for field in fields:
                columns.append(field.strip(" *"))
            price_column = columns.index("Hourly Price")
        elif name.startswith("---"):
            continue
        elif name.startswith("~~"):
            skipped += 1
        else:
            if price_column is None or len(fields) <= price_column:
                raise ValueError("The GPU price table format has changed.")
            price = fields[price_column].strip()
            if not price.startswith("$") or not name or name in rates:
                raise ValueError("Unexpected hardware name or price: " + name)
            rate = Decimal(price[1:])
            if not rate.is_finite() or rate <= 0:
                raise ValueError("Unexpected GPU rate: " + price)
            rates[name] = rate
    if not rates:
        raise ValueError("No active GPU rates found.")
    return rates, skipped


def refresh():
    response = requests.get(SOURCE, timeout=30)
    response.raise_for_status()
    rates, skipped = read_gpu_prices(response.text)
    downloaded = datetime.now(timezone.utc).date().isoformat()
    temporary = DESTINATION.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["hardware", "usd_per_hour", "downloaded_on"])
        for name, rate in rates.items():
            writer.writerow([name, rate, downloaded])
    temporary.replace(DESTINATION)
    print(f"Saved {len(rates)} GPU prices on {downloaded}; skipped {skipped} retired entries.")


if __name__ == "__main__":
    refresh()
