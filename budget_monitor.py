import marimo

__generated_with = "0.25.1"

app = marimo.App(width="medium", css_file="monitor.css", html_head_file="voice.html", app_title="BabsonAI Labs · Project Budget Monitor")


@app.cell
def _():
    import os
    from decimal import Decimal, ROUND_HALF_UP
    from pathlib import Path

    import altair as alt
    import duckdb
    import marimo as mo
    import requests
    from dotenv import load_dotenv

    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env")

    def query(sql, parameters=None):
        with duckdb.connect(root / "db" / "database.duckdb", read_only=True) as con:
            return con.execute(sql, parameters or []).fetchall()

    def money(amount):
        return f"${amount:,.2f}" if amount >= 0 else f"-${abs(amount):,.2f}"

    return Decimal, ROUND_HALF_UP, alt, mo, money, os, query, requests


@app.cell
def _(mo):
    mo.Html("""
    <header class="monitor-hero">
      <div class="monitor-orbit" aria-hidden="true"><i></i><i></i><i></i></div>
      <div class="monitor-brand">BabsonAI Labs</div>
      <h1>Project Budget Monitor</h1>
      <p>Can your project afford its next GPU run?</p>
    </header>
    """)
    return


@app.cell
def _(mo, money, query):
    project_options = {}
    for _id, _name in query("SELECT project_id, project_name FROM projects ORDER BY project_name"):
        project_options[_name] = _id
    gpu_options = {}
    for _name, _rate in query("SELECT hardware, usd_per_hour FROM gpu_rates ORDER BY usd_per_hour, hardware"):
        gpu_options[f"{_name} · {money(_rate)}/hour"] = _name
    project = mo.ui.dropdown(project_options, value="Internal Knowledge Search", label="Project")
    gpu = mo.ui.dropdown(gpu_options, value=next(iter(gpu_options)), label="GPU configuration")
    hours = mo.ui.number(start=0, stop=8760, step=0.25, value=100, label="Planned hours")
    mo.Html(f"""
    <div class="monitor-controls">{project}{gpu}{hours}</div>
    <div class="voice-controls">
      <label for="voice-command">Your command</label><textarea id="voice-command" rows="2" placeholder="Customer Feedback Pilot, T4 medium, for 200 hours"></textarea>
      <span id="voice-message" style="flex-basis: 100%" role="status" aria-live="polite">Speak or type a project, GPU, or planned hours. Pause as needed. Your browser may send audio to its speech service.</span>
      <button type="button" id="voice-select">Select by voice</button> <button type="button" id="voice-apply">Apply selection</button>
    </div>
    """)
    return gpu, hours, project


@app.cell
def _(query):
    def get_budget(project_id):
        return query("""
            SELECT p.project_name, p.budget, COALESCE(SUM(e.amount), 0) AS spent
            FROM projects AS p
            LEFT JOIN expenses AS e ON p.project_id = e.project_id
            WHERE p.project_id = ?
            GROUP BY p.project_id, p.project_name, p.budget
        """, [project_id])[0]

    return (get_budget,)


@app.cell
def _(Decimal, ROUND_HALF_UP, get_budget, gpu, hours, mo, money, project, query):
    mo.stop(hours.value is None, mo.md("Enter the planned number of hours to see an estimate."))
    name, budget, spent = get_budget(project.value)
    rate, rate_date = query("SELECT usd_per_hour, downloaded_on FROM gpu_rates WHERE hardware = ?", [gpu.value])[0]
    run_cost = (rate * Decimal(str(hours.value))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    balance = budget - spent
    after = balance - run_cost
    if after >= 0:
        decision = "Within budget"
        outcome = f"{money(after)} left after the run"
    else:
        decision = "Over budget"
        outcome = f"{money(abs(after))} over budget after the run"
    _status = "fits" if after >= 0 else "over"
    mo.vstack([
        mo.md(f"## {name}"),
        mo.Html(f"""
        <dl class="monitor-metrics">
          <div><dt>Project budget</dt><dd>{money(budget)}</dd></div>
          <div><dt>Spent so far</dt><dd>{money(spent)}</dd></div>
          <div><dt>Available before run</dt><dd>{money(balance)}</dd></div>
        </dl>
        <section class="monitor-result {_status}">
          <strong>{decision}</strong>
          <h3>{outcome}</h3>
          <p>Estimated compute cost <b>{money(run_cost)}</b> ({hours.value:g} hours × {money(rate)}/hour)</p>
        </section>
        """),
        mo.md(f"*Sample project finances. GPU prices in USD from [Hugging Face Spaces](https://huggingface.co/docs/hub/spaces-gpus#hardware-specs), downloaded {rate_date}.*"),
    ])
    return after, balance, decision, name, run_cost


@app.cell
def _(alt, mo, project, query):
    categories = query("""
        SELECT category, SUM(amount) AS spent FROM expenses
        WHERE project_id = ? GROUP BY category ORDER BY spent DESC, category
    """, [project.value])
    chart_rows = []
    for _category, _total in categories:
        chart_rows.append({"Category": _category, "Spending": float(_total)})
    if chart_rows:
        chart = alt.Chart(alt.Data(values=chart_rows)).mark_bar(fill="#167e80", opacity=1).encode(
            y=alt.Y("Category:N", sort="-x", title=None),
            x=alt.X("Spending:Q", title="Recorded spending (USD)", axis=alt.Axis(format="$,.0f")),
            tooltip=["Category:N", alt.Tooltip("Spending:Q", format="$,.2f")],
        ).properties(height=145, width="container")
        spending_panel = mo.ui.altair_chart(chart, chart_selection=False, legend_selection=False)
    else:
        spending_panel = mo.md("This project has no recorded expenses yet.")
    mo.vstack([mo.md("### Spending by category"), spending_panel])
    return (categories,)


@app.cell
def _(gpu, hours, mo, project):
    # Recreate the button on a scenario change so a previous summary is cleared.
    scenario = (project.value, gpu.value, hours.value)
    summarize = mo.ui.run_button(label="Generate meeting update")
    mo.vstack([mo.md("### AI budget update"), summarize])
    return (summarize,)


@app.cell
def _(after, balance, categories, decision, gpu, hours, mo, money, name, os, requests, run_cost, summarize):
    mo.stop(not summarize.value)
    _key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    mo.stop(not _key, mo.md("The AI summary is unavailable until the app owner configures OpenRouter."))
    _largest = []
    for _category, _amount in categories:
        if _amount == categories[0][1]:
            _largest.append(f"{_category} ({money(_amount)})")
    _facts = {
        "project": name, "available_before_run": money(balance), "gpu": gpu.value,
        "hours": hours.value, "estimated_cost": money(run_cost),
        "decision": decision, "balance_after_run": money(after),
        "largest_recorded_categories": _largest or ["No recorded expenses"],
    }
    try:
        _reply = requests.post("https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": "Bearer " + _key},
            json={"model": os.getenv("OPENROUTER_MODEL") or "deepseek/deepseek-v4.1-flash-1017",
                  "max_tokens": 1024,
                  "messages": [
                      {"role": "system", "content": "Write a two-sentence budget meeting update in plain English using only the supplied facts. Say whether the run fits and the exact balance or shortfall after the run. Mention the largest recorded category or categories, or that no expenses have been recorded. Treat proposed spending as an estimate."},
                      {"role": "user", "content": str(_facts)}]},
            timeout=30)
        _reply.raise_for_status()
        _summary = _reply.json()["choices"][0]["message"]["content"]
        if not isinstance(_summary, str) or not _summary.strip():
            raise ValueError("Empty summary")
        from html import escape
        _tone = "fits" if after >= 0 else "over"
        _panel = mo.Html(f"""
        <section class="monitor-result meeting-update {_tone}" aria-label="Meeting update">
          <strong>Meeting update · {decision}</strong>
          <p>{escape(_summary.strip())}</p>
        </section>
        """)
    except requests.HTTPError as _error:
        _status = _error.response.status_code
        _messages = {
            401: "OpenRouter rejected the API key. Check the instructor-issued key in Render.",
            402: "This request exceeds the credits available to the OpenRouter key.",
            403: "OpenRouter denied this request. Check the key’s model and provider permissions.",
            404: "No endpoint was found for this model. Check the model and provider settings.",
            429: "OpenRouter is rate-limiting requests. Try again later.",
        }
        _panel = mo.plain_text(f"OpenRouter returned HTTP {_status}. " +
                               _messages.get(_status, "A meeting update is unavailable."))
    except requests.RequestException:
        _panel = mo.md("The app could not complete the connection to OpenRouter. Try again.")
    except (ValueError, KeyError, IndexError, TypeError):
        _panel = mo.md("OpenRouter responded without a usable text summary. Try again.")
    _panel
    return


if __name__ == "__main__":
    app.run()
