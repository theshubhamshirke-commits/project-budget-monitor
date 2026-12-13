"""Rebuild the BabsonAI Labs database from its original sample CSV files."""

from pathlib import Path
import duckdb


def build_database():
    folder = Path(__file__).resolve().parent
    target = folder / "database.duckdb"
    temporary = folder / "database.build.duckdb"
    temporary.unlink(missing_ok=True)
    with duckdb.connect(temporary) as con:
        con.execute("""
            CREATE TABLE people (
                person_id INTEGER PRIMARY KEY,
                first_name VARCHAR NOT NULL,
                last_name VARCHAR NOT NULL,
                work_email VARCHAR NOT NULL UNIQUE,
                title VARCHAR NOT NULL,
                start_date DATE NOT NULL,
                manager_id INTEGER REFERENCES people(person_id),

                CHECK (
                    manager_id IS NULL OR manager_id <> person_id
                )
            );

            CREATE TABLE projects (
                project_id INTEGER PRIMARY KEY,
                project_name VARCHAR NOT NULL,
                client_name VARCHAR,
                category VARCHAR NOT NULL
                    CHECK (
                        category IN (
                            'LLM app',
                            'data pipeline',
                            'internal tool'
                        )
                    ),
                budget DECIMAL(12, 2) NOT NULL CHECK (budget > 0),
                start_date DATE NOT NULL,
                status VARCHAR NOT NULL DEFAULT 'planned'
                    CHECK (
                        status IN ('planned', 'active', 'paused', 'done')
                    )
            );

            CREATE TABLE project_memberships (
                person_id INTEGER REFERENCES people(person_id),
                project_id INTEGER REFERENCES projects(project_id),
                project_role VARCHAR NOT NULL,
                weekly_hours DECIMAL(5, 2) NOT NULL
                    CHECK (weekly_hours BETWEEN 1 AND 40),
                joined_date DATE NOT NULL,

                PRIMARY KEY (person_id, project_id)
            );

            CREATE TABLE tasks (
                task_id INTEGER PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(project_id),
                description VARCHAR NOT NULL,
                created_date DATE NOT NULL,
                assigned_person_id INTEGER REFERENCES people(person_id),
                assigned_date DATE,
                due_date DATE NOT NULL,
                completed_date DATE,

                CHECK (
                    completed_date IS NULL
                    OR completed_date >= created_date
                ),

                CHECK (
                    (assigned_person_id IS NULL AND assigned_date IS NULL)
                    OR
                    (assigned_person_id IS NOT NULL AND assigned_date IS NOT NULL)
                ),

                CHECK (
                    assigned_date IS NULL
                    OR assigned_date >= created_date
                )
            );

            CREATE TABLE expenses (
                expense_id INTEGER PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(project_id),
                expense_date DATE NOT NULL,
                amount DECIMAL(12, 2) NOT NULL CHECK (amount > 0),
                category VARCHAR NOT NULL
                    CHECK (
                        category IN (
                            'GPU cloud',
                            'data labeling',
                            'software',
                            'travel'
                        )
                    ),
                note VARCHAR NOT NULL
            );
        """)

        # Locate the folder containing the CSV files.
        _data_folder = folder / "data"

        # Read employees in ID order: managers come before their reports.
        _people_rows = con.execute(
            "SELECT * FROM read_csv(?, header = true) ORDER BY person_id",
            [str(_data_folder / "people.csv")]
        ).fetchall()

        # Insert employees individually because people references itself.
        for _person in _people_rows:
            con.execute(
                "INSERT INTO people VALUES (?, ?, ?, ?, ?, ?, ?)",
                _person
            )

        # Load the remaining tables in dependency order.
        for _table in [
            "projects",
            "project_memberships",
            "tasks",
            "expenses"
        ]:
            _csv_path = str(_data_folder / f"{_table}.csv")

            con.execute(
                f"INSERT INTO {_table} SELECT * FROM read_csv(?, header = true)",
                [_csv_path]
            )


        con.execute("""
            CREATE TABLE gpu_rates (
                hardware VARCHAR PRIMARY KEY,
                usd_per_hour DECIMAL(10, 2) NOT NULL CHECK (usd_per_hour > 0),
                downloaded_on DATE NOT NULL
            )
        """)
        con.execute("INSERT INTO gpu_rates SELECT * FROM read_csv(?, header = true)",
                    [str(_data_folder / "gpu_rates.csv")])

        # Save a query for the founders' weekly budget review.
        con.execute("""
            CREATE OR REPLACE VIEW project_budget_summary AS
            SELECT
                p.project_id,
                p.project_name,
                p.budget,
                COALESCE(SUM(e.amount), 0) AS total_expenses,
                p.budget - COALESCE(SUM(e.amount), 0) AS remaining_budget
            FROM projects AS p
            LEFT JOIN expenses AS e
                ON p.project_id = e.project_id
            GROUP BY
                p.project_id,
                p.project_name,
                p.budget;
        """)

        # Display the number of rows actually loaded into each table.
        for _table in [
            "people",
            "projects",
            "project_memberships",
            "tasks",
            "expenses"
        ]:
            _count = con.execute(
                f"SELECT COUNT(*) FROM {_table}"
            ).fetchall()[0][0]

            print(f"{_table}: {_count} rows")
    temporary.replace(target)


if __name__ == "__main__":
    build_database()
