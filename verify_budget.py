"""Compare the notebook's budget query with independent sums from the original CSVs."""
import csv
from decimal import Decimal
from pathlib import Path

from budget_monitor import app


def read_csv(name):
    path = Path(__file__).resolve().parent / "db" / "data" / name
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def verify():
    _, notebook = app.run()
    projects = read_csv("projects.csv")
    expenses = read_csv("expenses.csv")
    for project in projects:
        spent = Decimal("0")
        for expense in expenses:
            if expense["project_id"] == project["project_id"]:
                spent += Decimal(expense["amount"])
        budget = Decimal(project["budget"])
        result = notebook["get_budget"](int(project["project_id"]))
        assert result == (project["project_name"], budget, spent)
        if project["project_name"] == notebook["name"]:
            rate = None
            for row in read_csv("gpu_rates.csv"):
                if row["hardware"] == notebook["gpu"].value:
                    rate = Decimal(row["usd_per_hour"])
            assert rate is not None
            cost = rate * Decimal(str(notebook["hours"].value))
            assert cost == notebook["run_cost"]
            after = budget - spent - cost
            assert after == notebook["after"]
            print(f"{project['project_name']}: budget {budget}, expenses {spent}, run {cost:.2f}, after {after:.2f}.")
    joined = notebook["query"]("SELECT COUNT(*) FROM projects p LEFT JOIN expenses e ON p.project_id = e.project_id")[0][0]
    summaries = notebook["query"]("SELECT COUNT(*) FROM project_budget_summary")[0][0]
    print(f"{len(projects)} projects and {len(expenses)} expenses -> {joined} joined rows -> {summaries} project summaries.")
    assert summaries == len(projects)
    print(f"All {len(projects)} notebook SQL results matched Python.")


if __name__ == "__main__":
    verify()
